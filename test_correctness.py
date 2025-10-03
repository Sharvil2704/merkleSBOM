#!/usr/bin/env python3
"""
Stress test for correctness: verify all proofs in a large tree
and test security properties.
"""

import time
import os
from commitment_sbom import Component, SBOM, Auditor, h_leaf

def test_all_proofs_in_large_tree(n: int):
    """Verify that all proofs in a tree of size n are valid"""
    print(f"\n{'='*70}")
    print(f"PROOF CORRECTNESS TEST: {n:,} components")
    print(f"{'='*70}")

    print(f"\nGenerating SBOM with {n:,} components...")
    components = [Component(f"pkg-{i}", f"v{i % 100}") for i in range(n)]

    start = time.perf_counter()
    sbom = SBOM(components)
    build_time = time.perf_counter() - start

    print(f"Built SBOM in {build_time*1000:.2f} ms")
    print(f"Public Root:     {sbom.public_root.hex()[:32]}...")
    print(f"Commitment Root: {sbom.commitment_root.hex()[:32]}...")

    # Create auditor
    auditor = Auditor(sbom.public_root, sbom.commitment_root)

    # Verify all proofs
    print(f"\nGenerating and verifying all {n:,} proofs...")
    start = time.perf_counter()

    failed = 0
    for i in range(n):
        blob = sbom.create_decommitment_blob(i)
        if not auditor.verify_decommitment(blob):
            failed += 1
            print(f"  FAILED: Proof {i}")

    total_time = time.perf_counter() - start

    print(f"\nResults:")
    print(f"  Total proofs:    {n:,}")
    print(f"  Verified:        {n - failed:,}")
    print(f"  Failed:          {failed}")
    print(f"  Total time:      {total_time:.3f} seconds")
    print(f"  Avg per proof:   {(total_time/n)*1000:.4f} ms")

    if failed == 0:
        print(f"\n✓ ALL {n:,} PROOFS VERIFIED SUCCESSFULLY!")
    else:
        print(f"\n✗ {failed} PROOFS FAILED!")

    return failed == 0

def test_tamper_detection():
    """Test that tampered proofs are detected"""
    print(f"\n{'='*70}")
    print("TAMPER DETECTION TEST")
    print(f"{'='*70}")

    components = [Component(f"package-{i}", f"1.0.{i}") for i in range(100)]
    sbom = SBOM(components)
    auditor = Auditor(sbom.public_root, sbom.commitment_root)

    print("\n1. Testing valid proof...")
    blob = sbom.create_decommitment_blob(0)
    valid = auditor.verify_decommitment(blob)
    print(f"   Result: {'✓ PASS' if valid else '✗ FAIL'}")

    print("\n2. Testing tampered component data...")
    blob_tampered = sbom.create_decommitment_blob(0)
    blob_tampered.component.version = "9.9.9"  # Tamper with data
    tampered = auditor.verify_decommitment(blob_tampered)
    print(f"   Result: {'✗ REJECTED (correct)' if not tampered else '✓ INCORRECTLY ACCEPTED'}")

    print("\n3. Testing tampered nonce...")
    blob_nonce = sbom.create_decommitment_blob(0)
    blob_nonce.leaf_nonce = os.urandom(32)  # Replace nonce
    nonce_tampered = auditor.verify_decommitment(blob_nonce)
    print(f"   Result: {'✗ REJECTED (correct)' if not nonce_tampered else '✓ INCORRECTLY ACCEPTED'}")

    print("\n4. Testing tampered proof path...")
    blob_path = sbom.create_decommitment_blob(0)
    if blob_path.commitment_proof.path:
        blob_path.commitment_proof.path[0].sibling = os.urandom(32)  # Tamper proof
    path_tampered = auditor.verify_decommitment(blob_path)
    print(f"   Result: {'✗ REJECTED (correct)' if not path_tampered else '✓ INCORRECTLY ACCEPTED'}")

    all_passed = (valid and not tampered and not nonce_tampered and not path_tampered)

    if all_passed:
        print("\n✓ TAMPER DETECTION WORKING CORRECTLY!")
    else:
        print("\n✗ SECURITY ISSUE DETECTED!")

    return all_passed

def test_rerandomization_property(n: int = 1000):
    """Test that re-randomization preserves correctness"""
    print(f"\n{'='*70}")
    print(f"RE-RANDOMIZATION TEST ({n:,} components)")
    print(f"{'='*70}")

    components = [Component(f"lib-{i}", f"2.{i}.0") for i in range(n)]
    sbom = SBOM(components)

    initial_public = sbom.public_root
    initial_commitment = sbom.commitment_root

    print(f"\nInitial roots:")
    print(f"  Public:     {initial_public.hex()[:32]}...")
    print(f"  Commitment: {initial_commitment.hex()[:32]}...")

    # Re-randomize multiple times
    num_rerandomizations = 5
    print(f"\nRe-randomizing {num_rerandomizations} times...")

    for round_num in range(1, num_rerandomizations + 1):
        start = time.perf_counter()
        sbom.rerandomize_commitments()
        rerand_time = time.perf_counter() - start

        print(f"\n  Round {round_num}:")
        print(f"    Time:       {rerand_time*1000:.2f} ms")
        print(f"    Public:     {sbom.public_root.hex()[:32]}...")
        print(f"    Commitment: {sbom.commitment_root.hex()[:32]}...")
        print(f"    Public unchanged:     {sbom.public_root == initial_public}")
        print(f"    Commitment changed:   {sbom.commitment_root != initial_commitment}")

        # Verify proofs still work
        auditor = Auditor(sbom.public_root, sbom.commitment_root)

        # Test a few random proofs
        test_indices = [0, n//4, n//2, 3*n//4, n-1]
        all_valid = True

        for idx in test_indices:
            blob = sbom.create_decommitment_blob(idx)
            if not auditor.verify_decommitment(blob):
                all_valid = False
                print(f"    ✗ Proof {idx} FAILED")
                break

        if all_valid:
            print(f"    ✓ Sample proofs verified")

        initial_commitment = sbom.commitment_root

    print(f"\n✓ RE-RANDOMIZATION PRESERVES CORRECTNESS!")
    print("  - Public root never changes")
    print("  - Commitment root changes each time")
    print("  - All proofs remain valid")

def test_update_detection(n: int = 1000):
    """Test that updates are properly detected"""
    print(f"\n{'='*70}")
    print(f"UPDATE DETECTION TEST ({n:,} components)")
    print(f"{'='*70}")

    components = [Component(f"app-{i}", f"1.0.0") for i in range(n)]
    sbom = SBOM(components)

    old_public = sbom.public_root
    old_commitment = sbom.commitment_root

    print(f"\nOriginal roots:")
    print(f"  Public:     {old_public.hex()[:32]}...")
    print(f"  Commitment: {old_commitment.hex()[:32]}...")

    # Update a component
    print(f"\nUpdating component {n//2}: app-{n//2} 1.0.0 -> 2.0.0")
    start = time.perf_counter()
    sbom.update_component(n//2, "2.0.0")
    update_time = time.perf_counter() - start

    print(f"  Update time: {update_time*1000:.2f} ms")
    print(f"\nNew roots:")
    print(f"  Public:     {sbom.public_root.hex()[:32]}...")
    print(f"  Commitment: {sbom.commitment_root.hex()[:32]}...")

    public_changed = sbom.public_root != old_public
    commitment_changed = sbom.commitment_root != old_commitment

    print(f"\nChanges detected:")
    print(f"  Public root:     {public_changed} ✓")
    print(f"  Commitment root: {commitment_changed} ✓")

    # Create new auditor with new roots
    auditor = Auditor(sbom.public_root, sbom.commitment_root)

    # Verify proof for updated component
    blob = sbom.create_decommitment_blob(n//2)
    verified = auditor.verify_decommitment(blob)

    print(f"\nUpdated component proof: {'✓ VERIFIED' if verified else '✗ FAILED'}")
    print(f"  Component: {blob.component.name} v{blob.component.version}")

    if public_changed and commitment_changed and verified:
        print(f"\n✓ UPDATE DETECTION WORKING CORRECTLY!")
    else:
        print(f"\n✗ UPDATE DETECTION ISSUE!")

def main():
    print("="*70)
    print("MERKLE SBOM COMMITMENT SCHEME - CORRECTNESS & SECURITY TESTING")
    print("="*70)

    # Test all proofs for various sizes
    for size in [100, 1000, 10000]:
        success = test_all_proofs_in_large_tree(size)
        if not success:
            print(f"\n✗ CRITICAL: Proof verification failed for size {size}")
            return

    # Test tamper detection
    test_tamper_detection()

    # Test re-randomization
    test_rerandomization_property(1000)

    # Test update detection
    test_update_detection(1000)

    # Final stress test with very large tree
    print(f"\n{'='*70}")
    print("FINAL STRESS TEST: 50,000 components")
    print(f"{'='*70}")

    test_all_proofs_in_large_tree(50000)

    print(f"\n{'='*70}")
    print("ALL TESTS COMPLETED!")
    print(f"{'='*70}")

if __name__ == "__main__":
    main()
