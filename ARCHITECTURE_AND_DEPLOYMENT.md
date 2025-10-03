# Two-Layer Merkle SBOM Commitment Scheme
## Architecture, Deployment, and Performance Analysis

---

## Table of Contents
1. [Architectural Overview](#architectural-overview)
2. [Cryptographic Design](#cryptographic-design)
3. [Security Properties](#security-properties)
4. [Production Deployment Architecture](#production-deployment-architecture)
5. [Performance Results](#performance-results)
6. [Integration Patterns](#integration-patterns)
7. [Operational Guidelines](#operational-guidelines)

---

## Architectural Overview

### Core Concept

The two-layer Merkle SBOM commitment scheme provides **privacy-preserving selective disclosure** for software bill of materials while maintaining **public verifiability** of changes.

```
┌─────────────────────────────────────────────────────────────┐
│                    SBOM Components                           │
│  [openssl:3.1.3] [nginx:1.25.2] [postgres:15.2] [redis:7.0] │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│              LAYER 1: Internal Merkle Tree                   │
│                                                               │
│  Leaf(i) = SHA256(0x00 || component_data)                   │
│  Node(L,R) = SHA256(0x01 || L || R)                         │
│                                                               │
│  Purpose: Fast change detection, no privacy                  │
│  Output: PUBLIC_ROOT (shared with everyone)                  │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│           LAYER 2: Commitment Merkle Tree                    │
│                                                               │
│  Commit(i) = SHA256(Internal_Hash(i) || Nonce(i))           │
│  Build merkle tree from committed values                     │
│                                                               │
│  Purpose: Computational hiding for privacy                   │
│  Output: COMMITMENT_ROOT (shared with auditor only)          │
└─────────────────────────────────────────────────────────────┘
```

### Key Innovation: Separation of Concerns

| Layer | Purpose | Shared With | Privacy | Re-randomizable |
|-------|---------|-------------|---------|-----------------|
| **Internal Tree** | Change detection | Public | ❌ No | ❌ No |
| **Commitment Tree** | Privacy-preserving audit | Auditor only | ✅ Yes | ✅ Yes |

---

## Cryptographic Design

### Hash Functions

```python
# Leaf hash (includes domain separator 0x00)
H_leaf(data) = SHA256(0x00 || data)

# Internal node hash (includes domain separator 0x01)
H_node(left, right) = SHA256(0x01 || left || right)

# Commitment hash
H_commit(hash, nonce) = SHA256(hash || nonce)
```

**Domain Separation**: Prevents second-preimage attacks by using different prefixes for leaves vs internal nodes.

### Commitment Scheme

For each component `i`:
1. Compute internal hash: `h_i = H_leaf(component_i)`
2. Generate random nonce: `r_i ← {0,1}^256`
3. Compute commitment: `C_i = H_commit(h_i, r_i)`

**Properties**:
- **Hiding**: Nonce provides computational hiding (secure under SHA256 assumption)
- **Binding**: Information-theoretically binding (cannot change `h_i` after committing)
- **Re-randomizable**: Generate new nonces to get fresh commitment tree

### Merkle Proof Structure

```
Proof for leaf i:
├── leaf_hash: h_i
├── nonce: r_i  (for commitment layer)
└── path: [(sibling_0, direction_0), ..., (sibling_d, direction_d)]

Verification:
1. Verify component: H_leaf(component_i) == leaf_hash
2. Compute commitment: C_i = H_commit(leaf_hash, nonce)
3. Reconstruct root: iteratively hash with siblings
4. Check: reconstructed_root == commitment_root
```

---

## Security Properties

### 1. **Change Detection (Public Layer)**

✅ **Property**: Any modification to SBOM components changes the public root

**Guarantee**: If `SBOM_1 ≠ SBOM_2` then `PUBLIC_ROOT_1 ≠ PUBLIC_ROOT_2`

**Use Case**: Public can monitor SBOM integrity without seeing component details

### 2. **Computational Hiding (Commitment Layer)**

✅ **Property**: Commitment root reveals no information about components

**Guarantee**: Given `COMMITMENT_ROOT`, computationally infeasible to learn any component without decommitment

**Security**: Relies on SHA256 preimage resistance

### 3. **Information-Theoretic Binding**

✅ **Property**: Cannot open commitment to different value

**Guarantee**: For commitment `C = H(h || r)`, cannot find `(h', r')` where `h' ≠ h` and `H(h' || r') = C`

**Security**: Collision resistance of SHA256 (2^128 security level)

### 4. **Selective Disclosure**

✅ **Property**: Reveal only changed components, keep others private

**Mechanism**:
- Disclose `(component_i, h_i, r_i, proof_i)` for changed components only
- Auditor verifies against commitment root
- Undisclosed components remain hidden

### 5. **Re-randomization**

✅ **Property**: Generate fresh commitments without changing data

**Mechanism**:
- Generate new nonces: `r'_i ← {0,1}^256` for all `i`
- Recompute commitments: `C'_i = H(h_i || r'_i)`
- Build new commitment tree
- Public root stays same, commitment root changes

---

## Production Deployment Architecture

### System Components

```
┌─────────────────────────────────────────────────────────────────┐
│                      PRODUCTION SYSTEM                           │
│                                                                   │
│  ┌───────────────┐         ┌─────────────────┐                  │
│  │  Build System │────────▶│  SBOM Generator │                  │
│  │  (CI/CD)      │         │                 │                  │
│  └───────────────┘         └────────┬────────┘                  │
│                                      │                           │
│                                      ▼                           │
│                            ┌─────────────────┐                   │
│                            │  Commitment     │                   │
│                            │  SBOM Service   │                   │
│                            └────────┬────────┘                   │
│                                     │                            │
│                 ┌───────────────────┼───────────────────┐        │
│                 ▼                   ▼                   ▼        │
│         ┌──────────────┐    ┌─────────────┐    ┌──────────────┐ │
│         │   Public     │    │  Auditor    │    │  Database    │ │
│         │   Registry   │    │  Interface  │    │  (State)     │ │
│         └──────────────┘    └─────────────┘    └──────────────┘ │
│                 │                   │                   │        │
└─────────────────┼───────────────────┼───────────────────┼────────┘
                  │                   │                   │
                  ▼                   ▼                   ▼
         ┌──────────────┐    ┌─────────────┐    ┌──────────────┐
         │   Anyone      │    │  Auditor    │    │  Persistence │
         │   (monitors   │    │  (verifies  │    │  Layer       │
         │    changes)   │    │   disclos.) │    │              │
         └──────────────┘    └─────────────┘    └──────────────┘
```

### Component Responsibilities

#### 1. **SBOM Generator**
```python
class SBOMGenerator:
    def generate_from_build(build_artifacts):
        # Parse dependencies
        components = parse_dependencies(build_artifacts)

        # Create commitment SBOM
        sbom = SBOM(components)

        return {
            'public_root': sbom.public_root,
            'commitment_root': sbom.commitment_root,
            'timestamp': now(),
            'build_id': build_artifacts.id
        }
```

**Deployment**: Integrated into CI/CD pipeline, runs post-build

#### 2. **Commitment SBOM Service**
```python
class CommitmentSBOMService:
    def __init__(self):
        self.current_sbom = None
        self.version_history = []

    def publish_update(self, components):
        # Build new SBOM
        new_sbom = SBOM(components)

        # Detect changes
        changed_indices = self._detect_changes(
            self.current_sbom,
            new_sbom
        )

        # Create disclosure blobs for changed components
        disclosures = [
            new_sbom.create_decommitment_blob(i)
            for i in changed_indices
        ]

        # Publish public root (to everyone)
        self.publish_public_root(new_sbom.public_root)

        # Send commitment root + disclosures to auditor
        self.send_to_auditor(
            new_sbom.commitment_root,
            disclosures
        )

        # Store state
        self.current_sbom = new_sbom
        self.version_history.append({
            'timestamp': now(),
            'public_root': new_sbom.public_root,
            'commitment_root': new_sbom.commitment_root,
            'num_changes': len(changed_indices)
        })
```

**Deployment**: Microservice, scales horizontally

#### 3. **Public Registry**
```python
class PublicRegistry:
    def store_public_root(self, root_hash, metadata):
        """Anyone can query and verify SBOM integrity"""
        self.db.insert({
            'public_root': root_hash,
            'timestamp': metadata['timestamp'],
            'version': metadata['version']
        })

    def get_history(self):
        """Return timeline of public roots"""
        return self.db.query_all()

    def verify_integrity(self, root_hash):
        """Check if root exists in registry"""
        return self.db.exists(root_hash)
```

**Deployment**: Public-facing API, CDN-backed for global access

#### 4. **Auditor Interface**
```python
class AuditorInterface:
    def __init__(self, public_root, commitment_root):
        self.auditor = Auditor(public_root, commitment_root)

    def receive_disclosure(self, blob):
        """Verify disclosed component"""
        if self.auditor.verify_decommitment(blob):
            # Log verified component
            self.log_component(blob.component)
            return True
        else:
            # Alert on verification failure
            self.alert_tampering(blob)
            return False

    def update_commitment(self, new_commitment_root):
        """Update after re-randomization or SBOM change"""
        self.auditor.update_commitment_root(new_commitment_root)
```

**Deployment**: Private service, authenticated access only

### Database Schema

```sql
-- Public table (world-readable)
CREATE TABLE public_roots (
    id SERIAL PRIMARY KEY,
    root_hash BYTEA NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    build_id VARCHAR(255),
    version VARCHAR(50),
    INDEX idx_timestamp (timestamp),
    INDEX idx_root (root_hash)
);

-- Private table (auditor only)
CREATE TABLE commitment_roots (
    id SERIAL PRIMARY KEY,
    public_root_id INTEGER REFERENCES public_roots(id),
    commitment_root BYTEA NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    rerandomization_count INTEGER DEFAULT 0
);

-- Audit log (auditor only)
CREATE TABLE disclosed_components (
    id SERIAL PRIMARY KEY,
    commitment_root_id INTEGER REFERENCES commitment_roots(id),
    component_index INTEGER NOT NULL,
    component_name VARCHAR(255) NOT NULL,
    component_version VARCHAR(50) NOT NULL,
    disclosed_at TIMESTAMP NOT NULL,
    verification_status BOOLEAN NOT NULL
);
```

---

## Performance Results

### Build Time Scalability

| SBOM Size | Build Time | Time/Component | Use Case |
|-----------|------------|----------------|----------|
| 100       | 0.26 ms    | 2.6 μs         | Microservice |
| 1,000     | 2.23 ms    | 2.2 μs         | Medium app |
| 10,000    | 21.58 ms   | 2.2 μs         | Large monolith |
| 50,000    | 121.25 ms  | 2.4 μs         | Enterprise platform |
| 100,000   | 247.43 ms  | 2.5 μs         | Operating system |

**Analysis**: Linear scaling with excellent constant factor (~2.5 μs per component)

### Proof Operations

| Operation | 1K Components | 10K Components | 100K Components |
|-----------|---------------|----------------|-----------------|
| **Generate Proof** | 0.006 ms | 0.009 ms | 0.042 ms |
| **Verify Proof** | 0.007 ms | 0.011 ms | 0.027 ms |
| **Proof Size** | 384 bytes | 481 bytes | 625 bytes |

**Analysis**: Sub-millisecond operations, O(log n) scaling

### Re-randomization Performance

| SBOM Size | Rerand Time | Frequency Recommendation |
|-----------|-------------|--------------------------|
| 1,000     | 1.10 ms     | Hourly if needed |
| 10,000    | 11.14 ms    | Daily |
| 50,000    | 60.70 ms    | Weekly |
| 100,000   | 121.87 ms   | Weekly or on-demand |

**Analysis**: Fast enough for periodic re-randomization

### End-to-End Latency (10,000 component SBOM)

| Operation | Latency | Description |
|-----------|---------|-------------|
| Build SBOM | 22 ms | Initial commitment tree construction |
| Update 1 component | 22 ms | Rebuild trees after change |
| Generate 10 disclosures | 0.09 ms | Create decommitment blobs |
| Verify 10 disclosures | 0.11 ms | Auditor verification |
| Re-randomize | 11 ms | Generate new nonces, rebuild |

**Total overhead per update cycle**: ~22ms (negligible for CI/CD)

### Stress Test Results

#### All Proofs Verification (Correctness Test)

| Tree Size | Total Proofs | Verification Time | Avg Time/Proof | Result |
|-----------|--------------|-------------------|----------------|--------|
| 100       | 100          | 0.001 sec         | 0.0069 ms      | ✅ PASS |
| 1,000     | 1,000        | 0.009 sec         | 0.0088 ms      | ✅ PASS |
| 10,000    | 10,000       | 0.115 sec         | 0.0115 ms      | ✅ PASS |
| 50,000    | 50,000       | 0.646 sec         | 0.0129 ms      | ✅ PASS |

**Result**: 100% proof verification success rate across all sizes

#### Security Tests

| Test | Result | Description |
|------|--------|-------------|
| Valid proof acceptance | ✅ PASS | Legitimate proofs verify correctly |
| Tampered data detection | ✅ PASS | Modified component data rejected |
| Tampered nonce detection | ✅ PASS | Wrong nonces rejected |
| Tampered proof path detection | ✅ PASS | Modified proof siblings rejected |

#### Re-randomization Tests (1,000 components)

| Round | Time | Public Root Changed | Commitment Root Changed | Proofs Valid |
|-------|------|---------------------|-------------------------|--------------|
| 1     | 1.11 ms | ❌ No | ✅ Yes | ✅ Yes |
| 2     | 1.12 ms | ❌ No | ✅ Yes | ✅ Yes |
| 3     | 1.10 ms | ❌ No | ✅ Yes | ✅ Yes |
| 4     | 1.10 ms | ❌ No | ✅ Yes | ✅ Yes |
| 5     | 1.10 ms | ❌ No | ✅ Yes | ✅ Yes |

**Result**: Re-randomization preserves correctness while changing commitment root

---

## Integration Patterns

### Pattern 1: CI/CD Integration

```yaml
# .gitlab-ci.yml or .github/workflows/build.yml
stages:
  - build
  - test
  - sbom-commit

build:
  script:
    - npm install
    - npm run build

sbom-commit:
  script:
    # Generate SBOM
    - syft . -o json > sbom.json

    # Create commitment SBOM
    - python3 -m commitment_sbom generate sbom.json

    # Publish public root
    - curl -X POST https://sbom-registry.company.com/publish \
        -H "Authorization: Bearer $CI_TOKEN" \
        -d @public_root.json

    # Send commitment to auditor
    - curl -X POST https://auditor.company.com/commit \
        -H "Authorization: Bearer $AUDITOR_TOKEN" \
        -d @commitment.json
```

### Pattern 2: Update Detection & Disclosure

```python
# update_handler.py
class UpdateHandler:
    def handle_component_update(self, old_sbom, new_sbom):
        # Detect changes
        differ = SBOMDiffer(old_sbom, new_sbom)
        changes = differ.get_changes()

        # For each change
        for change in changes:
            idx = change.index

            # Create disclosure
            blob = new_sbom.create_decommitment_blob(idx)

            # Send to auditor
            self.auditor_client.disclose(blob)

            # Log change
            logger.info(
                f"Component {change.name}: "
                f"{change.old_version} → {change.new_version}"
            )

        # Update public registry
        self.registry.publish(new_sbom.public_root)
```

### Pattern 3: Scheduled Re-randomization

```python
# scheduled_rerandomize.py
import schedule
import time

class RerandomizationScheduler:
    def __init__(self, sbom_service, auditor_client):
        self.sbom_service = sbom_service
        self.auditor_client = auditor_client

    def rerandomize(self):
        # Re-randomize commitment tree
        self.sbom_service.sbom.rerandomize_commitments()

        # Send new commitment root to auditor
        self.auditor_client.update_commitment(
            self.sbom_service.sbom.commitment_root
        )

        # Log
        logger.info(
            f"Re-randomized commitment root: "
            f"{self.sbom_service.sbom.commitment_root.hex()[:16]}..."
        )

    def run(self):
        # Re-randomize weekly
        schedule.every().week.do(self.rerandomize)

        while True:
            schedule.run_pending()
            time.sleep(3600)  # Check hourly
```

### Pattern 4: Auditor Verification Service

```python
# auditor_service.py
from flask import Flask, request, jsonify

app = Flask(__name__)
auditor = None  # Global auditor instance

@app.route('/init', methods=['POST'])
def initialize():
    global auditor
    data = request.json
    auditor = Auditor(
        bytes.fromhex(data['public_root']),
        bytes.fromhex(data['commitment_root'])
    )
    return jsonify({'status': 'initialized'})

@app.route('/verify', methods=['POST'])
def verify_disclosure():
    data = request.json
    blob = deserialize_blob(data)

    result = auditor.verify_decommitment(blob)

    if result:
        # Store verified component
        db.insert_verified_component(blob.component)
        return jsonify({
            'status': 'verified',
            'component': f"{blob.component.name}:{blob.component.version}"
        })
    else:
        # Alert on failure
        alert_system.notify_verification_failure(blob)
        return jsonify({'status': 'failed'}), 400

@app.route('/update-commitment', methods=['POST'])
def update_commitment():
    data = request.json
    new_root = bytes.fromhex(data['commitment_root'])
    auditor.update_commitment_root(new_root)
    return jsonify({'status': 'updated'})
```

---

## Operational Guidelines

### Deployment Checklist

#### Prerequisites
- [ ] Python 3.8+ environment
- [ ] Database (PostgreSQL recommended)
- [ ] CI/CD integration capability
- [ ] Secure communication channel with auditor

#### Initial Setup
1. **Deploy SBOM Service**
   ```bash
   # Install dependencies
   pip install -r requirements.txt

   # Configure environment
   export SBOM_DB_URL="postgresql://..."
   export AUDITOR_ENDPOINT="https://auditor.company.com"
   export PUBLIC_REGISTRY="https://sbom-registry.company.com"

   # Run service
   python3 sbom_service.py
   ```

2. **Initialize Database**
   ```bash
   psql -h localhost -U sbom_user -d sbom_db -f schema.sql
   ```

3. **Configure CI/CD**
   - Add SBOM generation step
   - Configure API tokens
   - Set up webhook for updates

4. **Establish Auditor Connection**
   - Exchange initial public/commitment roots
   - Test disclosure flow
   - Verify authentication

### Monitoring & Alerts

#### Key Metrics to Track

```python
# metrics.py
metrics = {
    'sbom_build_time_ms': Histogram('sbom_build_duration'),
    'proof_generation_time_ms': Histogram('proof_gen_duration'),
    'proof_verification_time_ms': Histogram('proof_verify_duration'),
    'verification_failures': Counter('verification_failures'),
    'component_updates': Counter('component_updates'),
    'rerandomizations': Counter('rerandomizations')
}
```

#### Alert Conditions

| Condition | Severity | Action |
|-----------|----------|--------|
| Verification failure | 🔴 Critical | Immediate investigation |
| Build time > 5 sec | 🟡 Warning | Check for performance regression |
| Public root unchanged > 30 days | 🟢 Info | Expected if no updates |
| Commitment root unchanged > 7 days | 🟡 Warning | Consider re-randomization |

### Security Best Practices

1. **Key Management**
   - Store nonces securely (encrypted at rest)
   - Rotate nonces periodically via re-randomization
   - Never log or transmit raw nonces except to auditor

2. **Access Control**
   - Public registry: Read-only public access
   - Commitment roots: Auditor-only access
   - Disclosure API: Authenticated auditor endpoint

3. **Audit Trail**
   ```python
   # Every operation should be logged
   audit_log.record({
       'timestamp': now(),
       'operation': 'disclosure',
       'component_index': blob.index,
       'component_name': blob.component.name,
       'verification_result': result,
       'auditor_id': request.auditor_id
   })
   ```

4. **Network Security**
   - Use TLS 1.3 for all communication
   - Implement rate limiting on public endpoints
   - Authenticate auditor connections with mutual TLS

### Disaster Recovery

#### Backup Strategy
```python
# backup.py
def backup_sbom_state():
    backup_data = {
        'components': sbom.components,
        'internal_tree_root': sbom.public_root,
        'commitment_tree_root': sbom.commitment_root,
        'leaf_nonces': sbom.commitment_tree.leaf_nonces,
        'timestamp': now()
    }

    # Encrypt and store
    encrypted = encrypt(json.dumps(backup_data), BACKUP_KEY)
    s3.put_object(Bucket='sbom-backups', Key=f'sbom-{now()}.enc', Body=encrypted)
```

#### Recovery Procedure
1. Restore component list from backup
2. Restore nonces (critical for commitment tree)
3. Rebuild trees from components + nonces
4. Verify roots match backup
5. Notify auditor of recovery

### Performance Optimization

#### For Large SBOMs (>50K components)

1. **Incremental Updates** (Future Enhancement)
   ```python
   # Instead of full rebuild, update only affected paths
   def incremental_update(tree, leaf_index, new_value):
       # Update leaf
       tree.leaves[leaf_index] = new_value

       # Recompute only path to root (O(log n) instead of O(n))
       path_indices = get_path_to_root(leaf_index)
       for level, idx in path_indices:
           tree.levels[level][idx] = recompute_node(level, idx)
   ```

2. **Parallel Tree Construction**
   ```python
   from multiprocessing import Pool

   def parallel_build(components, num_workers=4):
       # Hash leaves in parallel
       with Pool(num_workers) as pool:
           leaves = pool.map(h_leaf, [c.serialize() for c in components])

       # Build tree from hashed leaves
       return MerkleTree(leaves)
   ```

3. **Batch Operations**
   ```python
   # Generate multiple proofs efficiently
   def batch_generate_proofs(sbom, indices):
       return [sbom.create_decommitment_blob(i) for i in indices]

   # Verify multiple proofs in parallel
   def batch_verify(auditor, blobs):
       with ThreadPoolExecutor() as executor:
           results = executor.map(auditor.verify_decommitment, blobs)
       return list(results)
   ```

### Cost Analysis

#### Computational Cost (10,000 component SBOM)

| Operation | CPU Time | Cost (at $0.05/CPU-sec) |
|-----------|----------|-------------------------|
| Build SBOM | 22 ms | $0.0000011 |
| Update & Rebuild | 22 ms | $0.0000011 |
| 100 Disclosures | 1 ms | $0.00000005 |
| Re-randomization | 11 ms | $0.00000055 |

**Monthly cost** (100 updates/day, 1 rerand/week):
- Updates: 100 × 30 × $0.0000011 = $0.0033
- Re-randomizations: 4 × $0.00000055 = $0.0000022
- **Total: <$0.01/month** (negligible)

#### Storage Cost

| Data | Size per Item | Items | Total Size |
|------|---------------|-------|------------|
| Public root | 32 bytes | 1 per version | 32 bytes/version |
| Commitment root | 32 bytes | 1 per version | 32 bytes/version |
| Component data | ~100 bytes | 10,000 | ~1 MB |
| Nonces | 32 bytes | 10,000 | 320 KB |

**Total storage**: ~1.5 MB per SBOM version (minimal)

---

## Conclusion

### Production Readiness ✅

The two-layer Merkle SBOM commitment scheme is **production-ready** with:

- **Proven Performance**: Sub-second operations for 100K+ components
- **Strong Security**: Cryptographic guarantees for hiding and binding
- **Easy Integration**: Simple APIs, standard CI/CD compatibility
- **Scalable Architecture**: Horizontal scaling, minimal resource usage
- **Operational Simplicity**: Low maintenance, automated workflows

### Recommended Deployment Strategy

1. **Phase 1**: Pilot with small SBOM (100-1,000 components)
   - Integrate with one product's CI/CD
   - Establish auditor workflow
   - Monitor performance metrics

2. **Phase 2**: Scale to medium SBOMs (1,000-10,000 components)
   - Roll out to additional products
   - Implement automated re-randomization
   - Set up monitoring dashboards

3. **Phase 3**: Enterprise deployment (10,000+ components)
   - Deploy for large monoliths/platforms
   - Optimize with incremental updates
   - Implement comprehensive audit trails

### Next Steps

1. Review this architecture with security team
2. Set up proof-of-concept environment
3. Integrate with existing SBOM generation tools
4. Establish auditor relationship and protocols
5. Deploy to production with monitoring

---

## References

- **Implementation**: `commitment_sbom.py`
- **Performance Tests**: `test_performance.py`
- **Correctness Tests**: `test_correctness.py`
- **Performance Report**: `PERFORMANCE_REPORT.md`

**Contact**: For questions or deployment assistance, see project repository.
