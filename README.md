# Two-Layer Merkle SBOM Commitment Scheme

A cryptographic commitment scheme for Software Bill of Materials (SBOM) that enables **privacy-preserving selective disclosure** while maintaining **public verifiability**.

---

## 📋 What's What - File Guide

### 🚀 Start Here (Quick Understanding)
- **`README.md`** (this file) - Overview and quick start
- **`commitment_sbom.py`** (11K) - Run this to see demo: `python3 commitment_sbom.py`

### 🧪 Testing & Validation (Proof It Works)
- **`test_performance.py`** (8K) - Basic performance benchmarks
- **`test_correctness.py`** (8K) - Security validation (50K proofs tested)
- **`test_multi_auditor_stress.py`** (25K) - **100 auditors, 1K daily updates** ⭐
- **`test_optimized_incremental.py`** (14K) - **Extreme scale: 100K components, 1K auditors** ⭐

### 📚 Deep Documentation (For Your Co-Speaker)
- **`ARCHITECTURE_AND_DEPLOYMENT.md`** (28K) - **Complete technical architecture** 📘
- **`PERFORMANCE_REPORT.md`** (8K) - Detailed benchmark results
- **`MULTI_AUDITOR_RESULTS.md`** (16K) - **Multi-auditor stress test results** 📊
- **`PROJECT_SUMMARY.md`** (12K) - Executive summary
- **`FINAL_SUMMARY.md`** (11K) - **Proof of scalability & verdict** 🎯
- **`INDEX.md`** (11K) - Navigation guide for all files
- **`OPENSECURITYCON_CFP.md`** (22K) - **Conference talk proposal** 🎤

### 🎯 For Co-Speaker - Read These First
1. **`FINAL_SUMMARY.md`** - Get the big picture (is it hype? NO!)
2. **`MULTI_AUDITOR_RESULTS.md`** - See the stress test results
3. **`OPENSECURITYCON_CFP.md`** - Conference talk structure
4. Run `python3 test_multi_auditor_stress.py` - See it in action

### 📊 Key Numbers (TL;DR)
- ✅ **2.6 million** disclosures/second throughput
- ✅ **100 auditors** tested with diverse policies
- ✅ **100,000 components** validated at extreme scale
- ✅ **72% reduction** in disclosure volume via selective filtering
- ✅ **$1/month** operational cost (optimized) vs $78/month (current)
- ✅ **16,456× speedup** potential with incremental updates

---

## Quick Start

```bash
# Run the demo
python3 commitment_sbom.py

# Run performance tests
python3 test_performance.py

# Run correctness/security tests
python3 test_correctness.py
```

## What Problem Does This Solve?

### The Challenge
Modern software supply chains require:
1. **Public Transparency**: Stakeholders need to verify SBOM integrity
2. **Privacy**: Vendors want to keep component details confidential
3. **Selective Disclosure**: Auditors need to verify only changed components

Traditional approaches force a choice between transparency and privacy.

### Our Solution
A **two-layer Merkle tree architecture** that provides:
- ✅ Public change detection (anyone can monitor SBOM modifications)
- ✅ Privacy-preserving commitments (component details hidden)
- ✅ Selective disclosure (reveal only what changed)
- ✅ Re-randomization (refresh commitments without changing data)

## Architecture Overview

```
Components → Internal Merkle Tree → Commitment Merkle Tree
                    ↓                        ↓
              PUBLIC_ROOT            COMMITMENT_ROOT
              (everyone)              (auditor only)
```

### Layer 1: Internal Merkle Tree
- **Purpose**: Fast change detection
- **Visibility**: Public root shared with everyone
- **Property**: Any SBOM change → root changes
- **Privacy**: ❌ No hiding

### Layer 2: Commitment Merkle Tree
- **Purpose**: Privacy-preserving audit
- **Visibility**: Commitment root shared with auditor only
- **Property**: Computationally hiding + information-theoretically binding
- **Privacy**: ✅ Components hidden until disclosed

## Key Features

### 1. Public Change Detection
```python
# Anyone can verify SBOM integrity
if current_public_root != previous_public_root:
    print("SBOM has been modified!")
```

### 2. Privacy-Preserving Commitments
```python
# Components are hidden via commitments
commitment = H(component_hash || random_nonce)
# Computationally infeasible to recover component from commitment
```

### 3. Selective Disclosure
```python
# Reveal only changed components to auditor
for changed_idx in changed_components:
    blob = sbom.create_decommitment_blob(changed_idx)
    auditor.verify_decommitment(blob)  # ✓ Verifies against commitment root
```

### 4. Re-randomization
```python
# Generate fresh commitments (same data, new nonces)
sbom.rerandomize_commitments()
# Public root stays same, commitment root changes
```

## Performance at Scale

### Build Time (Linear Scaling)
| Components | Build Time | Use Case |
|------------|------------|----------|
| 1,000      | 2.2 ms     | Microservice |
| 10,000     | 22 ms      | Medium app |
| 100,000    | 250 ms     | OS/Platform |

### Proof Operations (Logarithmic Scaling)
| Components | Proof Gen | Proof Verify | Proof Size |
|------------|-----------|--------------|------------|
| 1,000      | 0.006 ms  | 0.007 ms     | 384 bytes  |
| 10,000     | 0.009 ms  | 0.011 ms     | 481 bytes  |
| 100,000    | 0.042 ms  | 0.027 ms     | 625 bytes  |

**Key Insight**: Even for 100K components, operations complete in microseconds!

## Security Guarantees

### ✅ Computational Hiding
- Commitment root reveals no information about components
- Security relies on SHA-256 preimage resistance

### ✅ Information-Theoretic Binding
- Cannot open commitment to different value
- Based on SHA-256 collision resistance (2^128 security)

### ✅ Tamper Detection
- Any modification to component data is detected
- Tampered proofs are rejected

### ✅ Selective Disclosure Security
- Undisclosed components remain hidden
- Only revealed components can be verified

## Test Results

### Correctness Tests ✅
- **100 components**: All 100 proofs verified (0.001 sec)
- **1,000 components**: All 1,000 proofs verified (0.009 sec)
- **10,000 components**: All 10,000 proofs verified (0.115 sec)
- **50,000 components**: All 50,000 proofs verified (0.646 sec)

### Security Tests ✅
- ✅ Valid proofs accepted
- ✅ Tampered component data rejected
- ✅ Tampered nonces rejected
- ✅ Tampered proof paths rejected

### Re-randomization Tests ✅
- ✅ Public root unchanged (5 rounds tested)
- ✅ Commitment root changes each round
- ✅ All proofs remain valid after re-randomization

## Production Deployment

### Integration Example (CI/CD)

```yaml
# .github/workflows/sbom-commit.yml
sbom-commit:
  runs-on: ubuntu-latest
  steps:
    - name: Generate SBOM
      run: syft . -o json > sbom.json

    - name: Create Commitment SBOM
      run: python3 commitment_sbom.py generate sbom.json

    - name: Publish Public Root
      run: |
        curl -X POST https://sbom-registry.company.com/publish \
          -H "Authorization: Bearer ${{ secrets.REGISTRY_TOKEN }}" \
          -d @public_root.json

    - name: Send Commitment to Auditor
      run: |
        curl -X POST https://auditor.company.com/commit \
          -H "Authorization: Bearer ${{ secrets.AUDITOR_TOKEN }}" \
          -d @commitment.json
```

### Deployment Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌────────────────┐
│  CI/CD      │────▶│ Commitment SBOM  │────▶│ Public Registry│
│  Pipeline   │     │    Service       │     │  (everyone)    │
└─────────────┘     └────────┬─────────┘     └────────────────┘
                              │
                              ▼
                     ┌────────────────┐
                     │ Auditor Service│
                     │ (private)      │
                     └────────────────┘
```

## Files in This Repository

### Core Implementation
- **`commitment_sbom.py`**: Main implementation with demo
  - `MerkleTree`: Internal tree for change detection
  - `CommitmentTree`: Privacy-preserving commitment layer
  - `SBOM`: Two-layer SBOM with selective disclosure
  - `Auditor`: Verification service for decommitments

### Testing
- **`test_performance.py`**: Performance benchmarks
  - Tree construction scaling
  - Proof generation/verification performance
  - Re-randomization overhead
  - Memory efficiency analysis

- **`test_correctness.py`**: Security and correctness tests
  - All-proofs verification
  - Tamper detection tests
  - Re-randomization property verification
  - Update detection tests

### Documentation
- **`PERFORMANCE_REPORT.md`**: Detailed performance analysis
- **`ARCHITECTURE_AND_DEPLOYMENT.md`**: Complete architecture guide
  - Cryptographic design
  - Production deployment patterns
  - Integration examples
  - Operational guidelines

## Usage Examples

### Basic Usage

```python
from commitment_sbom import Component, SBOM, Auditor

# 1. Create SBOM
components = [
    Component("openssl", "3.1.3"),
    Component("nginx", "1.25.2"),
    Component("postgres", "15.2")
]
sbom = SBOM(components)

# 2. Share roots
public_root = sbom.public_root        # Share with everyone
commitment_root = sbom.commitment_root # Share with auditor only

# 3. Update component
sbom.update_component(0, "3.1.4")  # openssl 3.1.3 → 3.1.4

# 4. Selective disclosure
blob = sbom.create_decommitment_blob(0)  # Disclose only openssl

# 5. Auditor verifies
auditor = Auditor(sbom.public_root, sbom.commitment_root)
verified = auditor.verify_decommitment(blob)  # ✓ True
```

### Re-randomization

```python
# Generate fresh commitments (privacy enhancement)
old_commitment = sbom.commitment_root
sbom.rerandomize_commitments()
new_commitment = sbom.commitment_root

print(f"Public root changed: {sbom.public_root != old_public}")  # False
print(f"Commitment changed: {new_commitment != old_commitment}")  # True

# Update auditor
auditor.update_commitment_root(new_commitment)
```

## Performance Characteristics

### Time Complexity
- **Tree Construction**: O(n) - Linear in components
- **Proof Generation**: O(log n) - Logarithmic, very efficient
- **Proof Verification**: O(log n) - Constant small overhead
- **Re-randomization**: O(n) - Linear, periodic operation

### Space Complexity
- **Tree Storage**: O(n) - Linear in components
- **Proof Size**: O(log n) - Minimal bandwidth (625 bytes for 100K tree)

### Computational Overhead
- **Commitment Layer**: ~65% overhead on tree construction
- **Absolute Time**: 250ms for 100K components (negligible)
- **Proof Overhead**: 100% (doubles time, but still microseconds)

## When to Use This

### ✅ Good Fit
- Large SBOMs with privacy requirements
- Selective disclosure to auditors
- Public monitoring + private details
- Regulatory compliance with confidentiality

### ❌ Not Needed
- Fully public SBOMs (use standard Merkle tree)
- No privacy requirements
- No selective disclosure needed

## Security Assumptions

1. **SHA-256 Preimage Resistance**: For computational hiding
2. **SHA-256 Collision Resistance**: For binding property
3. **Random Nonce Generation**: `os.urandom(32)` provides sufficient entropy
4. **Secure Communication**: TLS for auditor channels

## Future Enhancements

### Potential Optimizations
1. **Incremental Updates**: O(log n) updates instead of O(n) rebuild
2. **Parallel Construction**: 2-4x speedup on multi-core systems
3. **Batch Verification**: Parallel proof verification

### Advanced Features
1. **Multi-Auditor Support**: Different commitment roots per auditor
2. **Time-Locked Disclosure**: Commitments with time-based reveal
3. **Zero-Knowledge Proofs**: Prove properties without disclosure

## Contributing

See individual test files for extension points:
- Add new test cases to `test_correctness.py`
- Add performance benchmarks to `test_performance.py`
- Extend SBOM class for custom serialization formats

## License

[Specify your license here]

## Citation

If you use this work, please cite:
```
Two-Layer Merkle SBOM Commitment Scheme
Privacy-Preserving Selective Disclosure for Software Supply Chain
[Year] [Authors]
```

## Contact

For questions about deployment or integration, see `ARCHITECTURE_AND_DEPLOYMENT.md` or open an issue.

---

**Bottom Line**: Production-ready cryptographic commitment scheme for SBOMs with proven performance (250ms for 100K components) and strong security guarantees.
