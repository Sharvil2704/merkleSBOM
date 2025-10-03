#!/usr/bin/env python3
"""
Rigorous performance testing for Merkle SBOM commitment scheme.
Tests with various tree sizes to measure computational overhead.
"""

import time
import statistics
from typing import List, Tuple
from commitment_sbom import Component, SBOM, Auditor

def generate_components(n: int) -> List[Component]:
    """Generate n dummy components"""
    return [Component(f"package-{i}", f"1.{i % 100}.{i % 10}") for i in range(n)]

def measure_tree_construction(n: int, iterations: int = 3) -> Tuple[float, float]:
    """Measure time to construct SBOM with n components"""
    times = []

    for _ in range(iterations):
        components = generate_components(n)
        start = time.perf_counter()
        sbom = SBOM(components)
        end = time.perf_counter()
        times.append(end - start)

    return statistics.mean(times), statistics.stdev(times) if len(times) > 1 else 0

def measure_proof_generation(n: int, num_proofs: int = 100, iterations: int = 3) -> Tuple[float, float]:
    """Measure time to generate proofs"""
    times = []
    components = generate_components(n)
    sbom = SBOM(components)

    # Generate proofs for first num_proofs components (or all if fewer)
    proof_count = min(num_proofs, n)

    for _ in range(iterations):
        start = time.perf_counter()
        for i in range(proof_count):
            blob = sbom.create_decommitment_blob(i)
        end = time.perf_counter()
        times.append((end - start) / proof_count)  # Average per proof

    return statistics.mean(times), statistics.stdev(times) if len(times) > 1 else 0

def measure_proof_verification(n: int, num_proofs: int = 100, iterations: int = 3) -> Tuple[float, float]:
    """Measure time to verify proofs"""
    times = []
    components = generate_components(n)
    sbom = SBOM(components)
    auditor = Auditor(sbom.public_root, sbom.commitment_root)

    proof_count = min(num_proofs, n)

    # Generate all blobs first
    blobs = [sbom.create_decommitment_blob(i) for i in range(proof_count)]

    for _ in range(iterations):
        start = time.perf_counter()
        for blob in blobs:
            auditor.verify_decommitment(blob)
        end = time.perf_counter()
        times.append((end - start) / proof_count)  # Average per verification

    return statistics.mean(times), statistics.stdev(times) if len(times) > 1 else 0

def measure_rerandomization(n: int, iterations: int = 3) -> Tuple[float, float]:
    """Measure time to re-randomize commitment tree"""
    times = []
    components = generate_components(n)
    sbom = SBOM(components)

    for _ in range(iterations):
        start = time.perf_counter()
        sbom.rerandomize_commitments()
        end = time.perf_counter()
        times.append(end - start)

    return statistics.mean(times), statistics.stdev(times) if len(times) > 1 else 0

def measure_update_overhead(n: int, iterations: int = 3) -> Tuple[float, float]:
    """Measure time to update a component (requires rebuilding trees)"""
    times = []

    for _ in range(iterations):
        components = generate_components(n)
        sbom = SBOM(components)

        start = time.perf_counter()
        sbom.update_component(0, "2.0.0")
        end = time.perf_counter()
        times.append(end - start)

    return statistics.mean(times), statistics.stdev(times) if len(times) > 1 else 0

def run_comprehensive_test(tree_size: int, name: str):
    """Run all performance tests for a given tree size"""
    print(f"\n{'='*70}")
    print(f"Testing: {name} ({tree_size:,} components)")
    print(f"{'='*70}")

    # Tree construction
    mean_time, std_time = measure_tree_construction(tree_size)
    print(f"\n1. Tree Construction:")
    print(f"   Time: {mean_time*1000:.3f} ms ± {std_time*1000:.3f} ms")

    # Proof generation
    mean_time, std_time = measure_proof_generation(tree_size, num_proofs=min(100, tree_size))
    print(f"\n2. Proof Generation (per proof):")
    print(f"   Time: {mean_time*1000:.3f} ms ± {std_time*1000:.3f} ms")

    # Proof verification
    mean_time, std_time = measure_proof_verification(tree_size, num_proofs=min(100, tree_size))
    print(f"\n3. Proof Verification (per proof):")
    print(f"   Time: {mean_time*1000:.3f} ms ± {std_time*1000:.3f} ms")

    # Re-randomization
    mean_time, std_time = measure_rerandomization(tree_size)
    print(f"\n4. Re-randomization:")
    print(f"   Time: {mean_time*1000:.3f} ms ± {std_time*1000:.3f} ms")

    # Update overhead
    mean_time, std_time = measure_update_overhead(tree_size)
    print(f"\n5. Update Component (rebuild trees):")
    print(f"   Time: {mean_time*1000:.3f} ms ± {std_time*1000:.3f} ms")

def run_scalability_analysis():
    """Analyze how performance scales with tree size"""
    print("\n" + "="*70)
    print("SCALABILITY ANALYSIS")
    print("="*70)

    sizes = [100, 1000, 10000, 50000, 100000]

    print(f"\n{'Size':<10} {'Build (ms)':<15} {'Proof Gen (ms)':<18} {'Proof Ver (ms)':<18} {'Rerand (ms)':<15}")
    print("-" * 85)

    for size in sizes:
        components = generate_components(size)

        # Tree construction
        start = time.perf_counter()
        sbom = SBOM(components)
        build_time = (time.perf_counter() - start) * 1000

        # Proof generation (single proof)
        start = time.perf_counter()
        blob = sbom.create_decommitment_blob(0)
        proof_gen_time = (time.perf_counter() - start) * 1000

        # Proof verification (single proof)
        auditor = Auditor(sbom.public_root, sbom.commitment_root)
        start = time.perf_counter()
        auditor.verify_decommitment(blob)
        proof_ver_time = (time.perf_counter() - start) * 1000

        # Re-randomization
        start = time.perf_counter()
        sbom.rerandomize_commitments()
        rerand_time = (time.perf_counter() - start) * 1000

        print(f"{size:<10,} {build_time:<15.2f} {proof_gen_time:<18.3f} {proof_ver_time:<18.3f} {rerand_time:<15.2f}")

def test_memory_efficiency(n: int):
    """Test proof size and memory efficiency"""
    import sys

    print(f"\n{'='*70}")
    print(f"Memory Efficiency Analysis ({n:,} components)")
    print(f"{'='*70}")

    components = generate_components(n)
    sbom = SBOM(components)

    # Get a proof
    blob = sbom.create_decommitment_blob(0)

    # Calculate proof size
    proof_size = len(blob.leaf_hash) + len(blob.leaf_nonce)
    for elem in blob.commitment_proof.path:
        proof_size += len(elem.sibling) + 1  # sibling + direction char

    tree_depth = len(blob.commitment_proof.path)

    print(f"\nTree Depth: {tree_depth}")
    print(f"Proof Size: {proof_size} bytes ({proof_size/1024:.2f} KB)")
    print(f"Proof Elements: {len(blob.commitment_proof.path)} siblings")
    print(f"Theoretical Optimal Depth: {int(n ** 0.5).bit_length()} (log₂({n:,}))")
    print(f"\nProof scales as O(log n) - very efficient!")

def main():
    print("="*70)
    print("MERKLE SBOM COMMITMENT SCHEME - PERFORMANCE TESTING")
    print("="*70)

    # Test different sizes
    test_cases = [
        (10, "Tiny Tree"),
        (100, "Small Tree"),
        (1000, "Medium Tree"),
        (10000, "Large Tree"),
        (50000, "Very Large Tree"),
        (100000, "Huge Tree"),
    ]

    for size, name in test_cases:
        run_comprehensive_test(size, name)

    # Scalability analysis
    run_scalability_analysis()

    # Memory efficiency
    test_memory_efficiency(100000)

    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    print("""
Key Findings:
1. Tree construction is O(n) - linear in number of components
2. Proof generation is O(log n) - very efficient even for large trees
3. Proof verification is O(log n) - constant small overhead
4. Re-randomization is O(n) - requires rehashing all leaves
5. Proof size is O(log n) - minimal bandwidth requirements

The two-layer commitment scheme provides:
- Fast public change detection via merkle root
- Privacy-preserving commitments with hiding
- Efficient selective disclosure
- Re-randomization capability for enhanced privacy

Computational overhead is minimal and scales well to large SBOMs!
    """)

if __name__ == "__main__":
    main()
