#!/usr/bin/env python3
# See notebook version for comments and explanations.
import os, hmac, hashlib, random, string, json
from dataclasses import dataclass
from typing import List, Tuple, Dict, Any

def H(x: bytes) -> bytes: return hashlib.sha256(x).digest()
def HMAC(key: bytes, msg: bytes) -> bytes: return hmac.new(key, msg, hashlib.sha256).digest()
def h_leaf(preimage: bytes) -> bytes: return H(b"\x00"+preimage)
def h_node(L: bytes, R: bytes) -> bytes: return H(b"\x01"+L+R)
@dataclass
class ProofElem: sibling: bytes; dir: str
@dataclass
class MerkleProof: leaf: bytes; path: List[ProofElem]

def build_levels(leaves: List[bytes]) -> List[List[bytes]]:
    if not leaves: raise ValueError("no leaves")
    levels=[leaves[:]]; cur=leaves[:]
    while len(cur)>1:
        nxt=[]
        for i in range(0,len(cur),2):
            L=cur[i]; R=cur[i+1] if i+1<len(cur) else cur[i]
            nxt.append(h_node(L,R))
        levels.append(nxt); cur=nxt
    return levels
def merkle_root(leaves: List[bytes]) -> bytes: return build_levels(leaves)[-1][0]
def make_proof(leaves: List[bytes], idx: int) -> MerkleProof:
    levels=build_levels(leaves); path=[]; i=idx
    for lev in levels[:-1]:
        if i%2==0: sib_i=i+1 if i+1<len(lev) else i; path.append(ProofElem(lev[sib_i],'L'))
        else: sib_i=i-1; path.append(ProofElem(lev[sib_i],'R'))
        i//=2
    return MerkleProof(levels[0][idx], path)
def verify_proof(leaf_hash: bytes, proof: MerkleProof, root: bytes) -> bool:
    acc=leaf_hash
    for pe in proof.path:
        acc=h_node(acc, pe.sibling) if pe.dir=='L' else h_node(pe.sibling, acc)
    return acc==root
def siblings_equal(p_old: MerkleProof, p_new: MerkleProof) -> bool:
    if len(p_old.path)!=len(p_new.path): return False
    for a,b in zip(p_old.path,p_new.path):
        if a.dir!=b.dir or a.sibling!=b.sibling: return False
    return True

@dataclass
class Component: name: str; version: str

class SBOM:
    def __init__(self, components: List[Component], key_salt: bytes):
        self.components=[Component(c.name,c.version) for c in components]
        self.key_salt=key_salt
        self.salts=[os.urandom(16) for _ in self.components]
        self.leaves=[self.leaf_hash(i) for i in range(len(self.components))]
        self.root=merkle_root(self.leaves)
    def preimage(self,i:int)->bytes:
        c=self.components[i]
        prf=HMAC(self.key_salt, f"{c.name}|{c.version}".encode())
        return b"name:"+c.name.encode()+b"|ver:"+c.version.encode()+b"|salt:"+self.salts[i]+b"|prf:"+prf
    def leaf_hash(self,i:int)->bytes: return h_leaf(self.preimage(i))
    def update_version(self,idx:int,new_version:str):
        self.components[idx].version=new_version
        self.salts[idx]=os.urandom(16)
        self.leaves[idx]=self.leaf_hash(idx)
        self.root=merkle_root(self.leaves)
    def proof(self,idx:int)->MerkleProof: return make_proof(self.leaves, idx)

class PredicateSet:
    def __init__(self, preds: List[str]):
        self.predicates=preds[:]
        self.leaves=[h_leaf(p.encode()) for p in self.predicates]
        self.root=merkle_root(self.leaves)
    def membership_proof(self,pred:str)->MerkleProof:
        i=self.predicates.index(pred)
        return make_proof(self.leaves,i)

class Budget:
    def __init__(self,k_tokens:int,key_budget:bytes):
        self.key_budget=key_budget
        self.tokens=[HMAC(self.key_budget, f"token:{i}".encode()) for i in range(k_tokens)]
        self.leaves=[h_leaf(t) for t in self.tokens]
        self.root=merkle_root(self.leaves)
        self._spent=set()
    def spend(self):
        for i,t in enumerate(self.tokens):
            if i not in self._spent:
                self._spent.add(i)
                proof=make_proof(self.leaves,i)
                nullifier=H(b"nullify|"+t)
                return t, proof, nullifier
        raise RuntimeError("Budget exhausted")

def sign_root(sign_key: bytes, label: str, root: bytes) -> bytes:
    return HMAC(sign_key, label.encode()+b"|"+root)
def verify_root(sign_key: bytes, label: str, root: bytes, sig: bytes) -> bool:
    return hmac.compare_digest(sig, sign_root(sign_key, label, root))

class Company:
    def __init__(self,name:str,components:List[Component],allowed_predicates:List[str],budget_tokens:int):
        self.name=name
        self.sign_key=os.urandom(32)
        self.key_salt=os.urandom(32)
        self.key_budget=os.urandom(32)
        self.sbom_old=SBOM(components,self.key_salt)
        self.pred_set=PredicateSet(allowed_predicates)
        self.budget=Budget(budget_tokens,self.key_budget)
        self.roots={'old':self.sbom_old.root,'predicate':self.pred_set.root,'budget':self.budget.root}
        self.sigs={'old':sign_root(self.sign_key,'sbom_old',self.roots['old']),
                   'predicate':sign_root(self.sign_key,'predicates',self.roots['predicate']),
                   'budget':sign_root(self.sign_key,'budget',self.roots['budget'])}
        self.sbom_new=None
    def update(self,updates:Dict[str,str]):
        self.sbom_new=SBOM(self.sbom_old.components,self.key_salt)
        self.sbom_new.salts=self.sbom_old.salts[:]
        self.sbom_new.leaves=self.sbom_old.leaves[:]
        self.sbom_new.root=self.sbom_old.root
        for i,c in enumerate(self.sbom_new.components):
            if c.name in updates:
                self.sbom_new.update_version(i, updates[c.name])
        self.roots['new']=self.sbom_new.root
        self.sigs['new']=sign_root(self.sign_key,'sbom_new',self.roots['new'])
    def build_disclosure(self,predicate_query:str)->Dict[str,Any]:
        if predicate_query not in self.pred_set.predicates: raise ValueError('Predicate not allowed')
        if not predicate_query.startswith('component:') or '==updated' not in predicate_query: raise ValueError('Unsupported predicate demo')
        target=predicate_query[len('component:'):].split('==')[0]
        idx=None
        for i,c in enumerate(self.sbom_old.components):
            if c.name==target: idx=i; break
        if idx is None: raise ValueError('Component not found')
        old_c=self.sbom_old.components[idx]; new_c=self.sbom_new.components[idx]
        if old_c.version==new_c.version: raise ValueError('Component did not change')
        token, token_proof, nullifier = self.budget.spend()
        pred_proof=self.pred_set.membership_proof(predicate_query)
        old_proof=self.sbom_old.proof(idx); new_proof=self.sbom_new.proof(idx)
        return {
            'roots':{'old':self.roots['old'].hex(),'new':self.roots['new'].hex(),'predicate':self.roots['predicate'].hex(),'budget':self.roots['budget'].hex()},
            'sigs':{'old':self.sigs['old'].hex(),'new':self.sigs['new'].hex(),'predicate':self.sigs['predicate'].hex(),'budget':self.sigs['budget'].hex()},
            'predicate':{'query':predicate_query,'proof':{'leaf':h_leaf(predicate_query.encode()).hex(),'path':[{'sib':pe.sibling.hex(),'dir':pe.dir} for pe in pred_proof.path]}},
            'budget':{'token':token.hex(),'proof':{'leaf':h_leaf(token).hex(),'path':[{'sib':pe.sibling.hex(),'dir':pe.dir} for pe in token_proof.path]},'nullifier':nullifier.hex()},
            'disclosure':{'index':idx,'name':old_c.name,'old_version':old_c.version,'new_version':new_c.version,
                          'key_salt':self.key_salt.hex(),'old_salt':self.sbom_old.salts[idx].hex(),'new_salt':self.sbom_new.salts[idx].hex(),
                          'old_leaf_hash':self.sbom_old.leaves[idx].hex(),'new_leaf_hash':self.sbom_new.leaves[idx].hex(),
                          'old_path':[{'sib':pe.sibling.hex(),'dir':pe.dir} for pe in old_proof.path],
                          'new_path':[{'sib':pe.sibling.hex(),'dir':pe.dir} for pe in new_proof.path]}
        }

class Auditor:
    def __init__(self,company_name:str,sign_key:bytes):
        self.company_name=company_name; self.sign_key=sign_key; self.nullifiers_seen=set()
    def _hex(self,x:str)->bytes: return bytes.fromhex(x)
    def verify_bundle(self,bundle:Dict[str,Any]):
        results={}
        root_old=self._hex(bundle['roots']['old']); root_new=self._hex(bundle['roots']['new'])
        root_pred=self._hex(bundle['roots']['predicate']); root_budg=self._hex(bundle['roots']['budget'])
        sig_old=self._hex(bundle['sigs']['old']); sig_new=self._hex(bundle['sigs']['new'])
        sig_pred=self._hex(bundle['sigs']['predicate']); sig_budg=self._hex(bundle['sigs']['budget'])
        results['sig_old_ok']=verify_root(self.sign_key,'sbom_old',root_old,sig_old)
        results['sig_new_ok']=verify_root(self.sign_key,'sbom_new',root_new,sig_new)
        results['sig_pred_ok']=verify_root(self.sign_key,'predicates',root_pred,sig_pred)
        results['sig_budg_ok']=verify_root(self.sign_key,'budget',root_budg,sig_budg)
        pred_query=bundle['predicate']['query'].encode()
        pred_leaf=self._hex(bundle['predicate']['proof']['leaf'])
        pred_path=[ProofElem(self._hex(pe['sib']), pe['dir']) for pe in bundle['predicate']['proof']['path']]
        results['predicate_ok']=verify_proof(h_leaf(pred_query), MerkleProof(pred_leaf,pred_path), root_pred)
        token=self._hex(bundle['budget']['token'])
        bud_leaf=self._hex(bundle['budget']['proof']['leaf'])
        bud_path=[ProofElem(self._hex(pe['sib']), pe['dir']) for pe in bundle['budget']['proof']['path']]
        nullifier=self._hex(bundle['budget']['nullifier'])
        results['budget_membership_ok']=verify_proof(h_leaf(token), MerkleProof(bud_leaf,bud_path), root_budg)
        results['budget_not_reused']=(nullifier not in self.nullifiers_seen)
        if results['budget_membership_ok'] and results['budget_not_reused']: self.nullifiers_seen.add(nullifier)
        idx=bundle['disclosure']['index']
        name=bundle['disclosure']['name']; oldv=bundle['disclosure']['old_version']; newv=bundle['disclosure']['new_version']
        key_salt=self._hex(bundle['disclosure']['key_salt']); old_salt=self._hex(bundle['disclosure']['old_salt']); new_salt=self._hex(bundle['disclosure']['new_salt'])
        prf_old=HMAC(key_salt, f"{name}|{oldv}".encode()); prf_new=HMAC(key_salt, f"{name}|{newv}".encode())
        pre_old=b"name:"+name.encode()+b"|ver:"+oldv.encode()+b"|salt:"+old_salt+b"|prf:"+prf_old
        pre_new=b"name:"+name.encode()+b"|ver:"+newv.encode()+b"|salt:"+new_salt+b"|prf:"+prf_new
        leaf_old=h_leaf(pre_old); leaf_new=h_leaf(pre_new)
        results['leaf_hash_match_old']=(leaf_old.hex()==bundle['disclosure']['old_leaf_hash'])
        results['leaf_hash_match_new']=(leaf_new.hex()==bundle['disclosure']['new_leaf_hash'])
        old_path=[ProofElem(self._hex(pe['sib']), pe['dir']) for pe in bundle['disclosure']['old_path']]
        new_path=[ProofElem(self._hex(pe['sib']), pe['dir']) for pe in bundle['disclosure']['new_path']]
        results['old_proof_ok']=verify_proof(leaf_old, MerkleProof(leaf_old,old_path), root_old)
        results['new_proof_ok']=verify_proof(leaf_new, MerkleProof(leaf_new,new_path), root_new)
        results['siblings_same']=siblings_equal(MerkleProof(leaf_old,old_path), MerkleProof(leaf_new,new_path))
        results['value_changed']=(oldv!=newv)
        overall=all(results.values())
        return overall, results

def rand_name(): return ''.join(random.choices(string.ascii_lowercase,k=random.randint(5,8)))
def make_random_components(n:int)->List[Component]:
    comps=[Component(rand_name(), f"{random.randint(0,3)}.{random.randint(0,9)}.{random.randint(0,9)}") for _ in range(n)]
    if n>=3:
        comps[0]=Component('openssl','3.1.3')
        comps[1]=Component('nginx','1.25.2')
    return comps

def practical_demo():
    random.seed()
    comps=make_random_components(random.randint(8,14))
    allowed=['component:openssl==updated','component:nginx==updated']
    company=Company('AcmeCloud', comps, allowed, budget_tokens=2)
    auditor=Auditor('AcmeCloud', company.sign_key)
    print('=== ONBOARDING ===')
    print('SBOM Root (v1):', company.roots['old'].hex())
    print('PredRoot:', company.roots['predicate'].hex())
    print('BudgRoot:', company.roots['budget'].hex(), '\n')
    print('=== UPDATE ===')
    company.update({'openssl':'3.1.4'})
    print('SBOM Root (v2):', company.roots['new'].hex(), '\n')
    print("=== AUDIT #1: 'component:openssl==updated' ===")
    b1=company.build_disclosure('component:openssl==updated')
    ok1,chk1=auditor.verify_bundle(b1)
    print('Audit #1 overall:', ok1)
    for k,v in chk1.items(): print(f'  {k:>22}: {v}')
    print('\n=== AUDIT #2: '"component:nginx==updated"' (expect prover abort) ===')
    try:
        b2=company.build_disclosure('component:nginx==updated')
        ok2,chk2=auditor.verify_bundle(b2)
        print('Audit #2 overall:', ok2)
        for k,v in chk2.items(): print(f'  {k:>22}: {v}')
    except Exception as e:
        print('Audit #2 aborted at prover:', str(e))
    print('\n=== AUDIT #3: Retry openssl (expect budget exhausted) ===')
    try:
        b3=company.build_disclosure('component:openssl==updated')
        ok3,chk3=auditor.verify_bundle(b3)
        print('Audit #3 overall:', ok3)
        for k,v in chk3.items(): print(f'  {k:>22}: {v}')
    except Exception as e:
        print('Audit #3 aborted at prover:', str(e))

if __name__=='__main__':
    practical_demo()
