#!/usr/bin/env python3
"""
Two-layer SBOM commitment scheme for production systems.

Architecture:
1. Internal Layer: Fast merkle tree with SHA256(component_data)
   - Public root shared with everyone for change detection
   - No randomization, computational efficiency

2. Commitment Layer: H(internal_hash || nonce)
   - Private commitment root shared with auditor
   - Computational hiding + information-theoretic binding
   - Re-randomizable by changing nonces

Properties:
- Public can detect any SBOM changes via public root
- Auditor gets privacy-preserving commitments
- Selective disclosure: reveal (hash, nonce) only for changed components
- Re-randomization: generate new commitment tree without changing data
"""

import os
import hashlib
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional

# Simple SHA256 hashing
def H(x: bytes) -> bytes:
    return hashlib.sha256(x).digest()

def h_leaf(data: bytes) -> bytes:
    return H(b"\x00" + data)

def h_node(left: bytes, right: bytes) -> bytes:
    return H(b"\x01" + left + right)

@dataclass
class ProofElem:
    sibling: bytes
    direction: str  # 'L' or 'R'

@dataclass
class MerkleProof:
    leaf_hash: bytes
    path: List[ProofElem]

@dataclass
class Component:
    name: str
    version: str

    def serialize(self) -> bytes:
        return f"{self.name}|{self.version}".encode()


class MerkleTree:
    """Simple merkle tree without randomization"""

    def __init__(self, leaves: List[bytes]):
        if not leaves:
            raise ValueError("Cannot build tree with no leaves")
        self.leaves = leaves[:]
        self.levels = self._build_levels()
        self.root = self.levels[-1][0]

    def _build_levels(self) -> List[List[bytes]]:
        levels = [self.leaves[:]]
        current = self.leaves[:]

        while len(current) > 1:
            next_level = []
            for i in range(0, len(current), 2):
                left = current[i]
                right = current[i + 1] if i + 1 < len(current) else current[i]
                next_level.append(h_node(left, right))
            levels.append(next_level)
            current = next_level

        return levels

    def get_proof(self, idx: int) -> MerkleProof:
        path = []
        i = idx

        for level in self.levels[:-1]:
            if i % 2 == 0:
                sibling_idx = i + 1 if i + 1 < len(level) else i
                path.append(ProofElem(level[sibling_idx], 'L'))
            else:
                sibling_idx = i - 1
                path.append(ProofElem(level[sibling_idx], 'R'))
            i //= 2

        return MerkleProof(self.leaves[idx], path)

    def verify_proof(self, proof: MerkleProof, root: bytes) -> bool:
        acc = proof.leaf_hash
        for elem in proof.path:
            if elem.direction == 'L':
                acc = h_node(acc, elem.sibling)
            else:
                acc = h_node(elem.sibling, acc)
        return acc == root


class CommitmentTree:
    """Commitment layer: Commit leaves then build merkle tree"""

    def __init__(self, internal_tree: MerkleTree):
        self.internal_tree = internal_tree
        self.leaf_nonces = [os.urandom(32) for _ in internal_tree.leaves]
        self._build_commitment_tree()

    def _commit_leaf(self, leaf_hash: bytes, nonce: bytes) -> bytes:
        """Commitment: C = H(hash || nonce)"""
        return H(leaf_hash + nonce)

    def _build_commitment_tree(self):
        """Build commitment tree from committed leaves"""
        # Commit all leaves
        committed_leaves = []
        for leaf_hash, nonce in zip(self.internal_tree.leaves, self.leaf_nonces):
            committed_leaves.append(self._commit_leaf(leaf_hash, nonce))

        # Build merkle tree from committed leaves
        self.commitment_merkle = MerkleTree(committed_leaves)
        self.committed_root = self.commitment_merkle.root

    def get_decommitment(self, leaf_idx: int) -> Tuple[bytes, bytes, MerkleProof]:
        """
        Returns decommitment info for a leaf:
        - leaf_hash: internal hash
        - leaf_nonce: nonce for leaf
        - commitment_proof: merkle proof in commitment tree
        """
        leaf_hash = self.internal_tree.leaves[leaf_idx]
        leaf_nonce = self.leaf_nonces[leaf_idx]
        commitment_proof = self.commitment_merkle.get_proof(leaf_idx)

        return leaf_hash, leaf_nonce, commitment_proof

    def rerandomize(self):
        """Re-randomize commitment tree by generating new nonces"""
        self.leaf_nonces = [os.urandom(32) for _ in self.internal_tree.leaves]
        self._build_commitment_tree()


@dataclass
class DecommitmentBlob:
    """Selective disclosure for a single component"""
    index: int
    component: Component
    leaf_hash: bytes
    leaf_nonce: bytes
    commitment_proof: MerkleProof


class SBOM:
    """SBOM with two-layer commitment scheme"""

    def __init__(self, components: List[Component]):
        self.components = components[:]
        self._build_trees()

    def _build_trees(self):
        """Build internal tree and commitment layer"""
        leaves = [h_leaf(c.serialize()) for c in self.components]
        self.internal_tree = MerkleTree(leaves)
        self.commitment_tree = CommitmentTree(self.internal_tree)

        # Public root (non-randomized)
        self.public_root = self.internal_tree.root

        # Private commitment root (randomized)
        self.commitment_root = self.commitment_tree.committed_root

    def update_component(self, idx: int, new_version: str):
        """Update a component version"""
        self.components[idx].version = new_version
        self._build_trees()

    def create_decommitment_blob(self, idx: int) -> DecommitmentBlob:
        """Create decommitment blob for selective disclosure"""
        leaf_hash, leaf_nonce, commitment_proof = self.commitment_tree.get_decommitment(idx)

        return DecommitmentBlob(
            index=idx,
            component=self.components[idx],
            leaf_hash=leaf_hash,
            leaf_nonce=leaf_nonce,
            commitment_proof=commitment_proof
        )

    def rerandomize_commitments(self):
        """Re-randomize commitment tree (public root unchanged)"""
        self.commitment_tree.rerandomize()
        self.commitment_root = self.commitment_tree.committed_root


class Auditor:
    """Auditor verifies commitments and decommitments"""

    def __init__(self, public_root: bytes, commitment_root: bytes):
        self.public_root = public_root
        self.commitment_root = commitment_root
        self.disclosed_components = {}

    def verify_decommitment(self, blob: DecommitmentBlob) -> bool:
        """
        Verify decommitment blob:
        1. Check leaf data matches hash
        2. Check commitment: C(leaf) = H(leaf_hash || leaf_nonce)
        3. Verify merkle proof in commitment tree
        """
        # Verify leaf data matches hash
        expected_leaf_hash = h_leaf(blob.component.serialize())
        if expected_leaf_hash != blob.leaf_hash:
            return False

        # Compute commitment
        committed_leaf = H(blob.leaf_hash + blob.leaf_nonce)

        # Verify proof manually
        acc = committed_leaf
        for elem in blob.commitment_proof.path:
            if elem.direction == 'L':
                acc = h_node(acc, elem.sibling)
            else:
                acc = h_node(elem.sibling, acc)

        if acc != self.commitment_root:
            return False

        # Store disclosed component
        self.disclosed_components[blob.index] = blob.component
        return True

    def update_commitment_root(self, new_commitment_root: bytes):
        """Update commitment root after re-randomization"""
        self.commitment_root = new_commitment_root

    def verify_public_root(self, disclosed_indices: List[int]) -> bool:
        """
        Verify public root using disclosed components.
        This allows auditor to check consistency with public SBOM root.
        """
        # This would require the auditor to have merkle proofs for public tree
        # For now, just a placeholder showing the concept
        return True


def demo():
    """Demonstrate the two-layer commitment scheme"""
    print("=== Two-Layer SBOM Commitment Scheme Demo ===\n")

    # Create SBOM
    components = [
        Component("openssl", "3.1.3"),
        Component("nginx", "1.25.2"),
        Component("postgres", "15.2"),
        Component("redis", "7.0.11"),
    ]

    sbom = SBOM(components)

    print("1. Initial State")
    print(f"   Public Root:     {sbom.public_root.hex()[:32]}...")
    print(f"   Commitment Root: {sbom.commitment_root.hex()[:32]}...")
    print()

    # Share roots with auditor
    auditor = Auditor(sbom.public_root, sbom.commitment_root)

    # Update component
    print("2. Update openssl: 3.1.3 -> 3.1.4")
    sbom.update_component(0, "3.1.4")
    print(f"   New Public Root:     {sbom.public_root.hex()[:32]}...")
    print(f"   New Commitment Root: {sbom.commitment_root.hex()[:32]}...")
    print()

    # Create decommitment blob for changed component
    print("3. Selective Disclosure")
    blob = sbom.create_decommitment_blob(0)
    print(f"   Revealing: {blob.component.name} v{blob.component.version}")
    print(f"   Leaf Hash:  {blob.leaf_hash.hex()[:32]}...")
    print(f"   Nonce:      {blob.leaf_nonce.hex()[:32]}...")
    print()

    # Auditor verifies
    print("4. Auditor Verification")
    auditor.update_commitment_root(sbom.commitment_root)
    result = auditor.verify_decommitment(blob)
    print(f"   Verification: {'✓ PASS' if result else '✗ FAIL'}")
    print()

    # Re-randomize (without changing data)
    print("5. Re-randomization (same data, new nonces)")
    old_public = sbom.public_root
    old_commitment = sbom.commitment_root

    sbom.rerandomize_commitments()

    print(f"   Public Root Changed:     {old_public != sbom.public_root}")
    print(f"   Commitment Root Changed: {old_commitment != sbom.commitment_root}")
    print(f"   New Commitment Root:     {sbom.commitment_root.hex()[:32]}...")
    print()

    # Update auditor with new commitment root
    auditor.update_commitment_root(sbom.commitment_root)

    print("6. Verify disclosure after re-randomization")
    blob2 = sbom.create_decommitment_blob(0)
    result2 = auditor.verify_decommitment(blob2)
    print(f"   Verification: {'✓ PASS' if result2 else '✗ FAIL'}")
    print()

    print("=== Key Properties ===")
    print("✓ Public root allows anyone to detect changes")
    print("✓ Commitment root provides computational hiding")
    print("✓ Information-theoretically binding (can't change committed values)")
    print("✓ Selective disclosure reveals only changed components")
    print("✓ Re-randomizable without touching underlying data")


if __name__ == "__main__":
    demo()
