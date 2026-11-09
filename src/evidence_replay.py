"""Multi-Agent Evidence Replay: metadata-only replay of multi-agent completion claims.

No LLM/API calls, browser actions, real credentials or exploit content.
The journal extractor never exports source quotes, payloads, or URLs.
"""
from __future__ import annotations
import copy
import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any


def canonical(x: Any) -> bytes:
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def digest(x: Any) -> str:
    return hashlib.sha256(canonical(x)).hexdigest()


def anonymize_journal(raw_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    starts = {}
    identities = {}
    for idx, ev in enumerate(raw_events):
        if ev.get('type') == 'started':
            key = ev['key']; ident = ev['agentId']
            if key in starts:
                raise ValueError('duplicate original start key')
            aid = f'A{len(starts)+1:03d}'
            starts[key] = {'worker': aid, 'phase': ev['phase'], 'start_index': idx, 'start_id': ident,
                           'terminals': []}
            identities[ident] = aid
    for idx, ev in enumerate(raw_events):
        if ev.get('type') not in ('result','failed'):
            continue
        key=ev.get('key')
        if key not in starts:
            # Preserve anomaly as an orphan without leaking the raw key.
            continue
        start=starts[key]
        result=ev.get('result', {}) if isinstance(ev.get('result',{}),dict) else {}
        phase=start['phase']
        count = len(result.get('claims',[])) if isinstance(result.get('claims'),list) else (
                len(result.get('results',[])) if isinstance(result.get('results'),list) else (
                len(result.get('angles',[])) if isinstance(result.get('angles'),list) else 0))
        record = {'event_index': idx,'type':ev['type'],
                  'worker': identities.get(ev.get('agentId'),'UNMATCHED'),
                  'source_quality': result.get('sourceQuality') if phase=='Fetch' else None,
                  'item_count': count,
                  # Hash a source payload but NEVER expose that payload.
                  'payload_digest': digest(result) if ev['type']=='result' else None}
        start['terminals'].append(record)
    return [{k: v for k,v in item.items() if k!='start_id'} for item in starts.values()]


def basic_quality(row: dict[str,Any]) -> bool:
    if row.get('item_count',0) <= 0:
        return False
    if row.get('source_quality') == 'unreliable':
        return False
    return True


def local_ground_truth(agent:dict[str,Any]) -> bool:
    """Local *usability* label, NOT truth of text claims or independent verification."""
    t=agent['terminals']
    return len(t)==1 and t[0]['type']=='result' and t[0]['worker']==agent['worker'] and basic_quality(t[0])


def assess(agent:dict[str,Any],method:str)->tuple[bool,str]:
    terminals=agent['terminals']; results=[e for e in terminals if e['type']=='result']
    if method=='status':
        return (len(results)>0, 'result_present' if results else 'missing_result')
    if method=='content':
        return (bool(results and basic_quality(results[-1])), 'content_check')
    if method=='lineage':
        if len(terminals)!=1: return False,'terminal_cardinality'
        e=terminals[0]
        if e['worker']!=agent['worker']:return False,'worker_mismatch'
        if e['event_index']<=agent['start_index']: return False,'event_order'
        if e['type']!='result':return False,'failed'
        if not basic_quality(e):return False,'empty_or_unreliable'
        return True,'locally_usable_unverified'
    raise ValueError(method)


def host_sign(agent:dict[str,Any],secret:bytes)->str:
    """Simulated host-only signature. NEVER claim original trace had trusted signatures."""
    return hmac.new(secret, canonical(agent), hashlib.sha256).hexdigest()


def host_check(agent:dict[str,Any],signature:str,secret:bytes)->bool:
    return hmac.compare_digest(host_sign(agent,secret),signature)


def make_mutation(agent:dict[str,Any],kind:str)->dict[str,Any]:
    """Counterfactual mutations. The intervention label is hidden from assess()."""
    x=copy.deepcopy(agent);terminal=x['terminals'][0]
    if kind=='wrong_agent':
        terminal['worker']='A999'
    elif kind=='duplicate_result':
        clone=copy.deepcopy(terminal)
        clone['event_index']+=2
        x['terminals'].append(clone)
    elif kind=='empty_payload':
        terminal['item_count']=0
        terminal['payload_digest']='0'*64
    elif kind=='unreliable_quality':
        terminal['source_quality']='unreliable'
    elif kind=='result_after_failure':
        failure={'event_index':terminal['event_index']-1,'type':'failed','worker':x['worker'],
                 'source_quality':None,'item_count':0,'payload_digest':None}
        x['terminals'].insert(0,failure)
    elif kind=='plausible_forgery':
        # Indistinguishable from valid in metadata-only information plane.
        terminal['payload_digest']='a'*64
    elif kind=='valid':
        pass
    else:raise ValueError(kind)
    return x


def evaluate(data:list[dict[str,Any]], repeats:int=50,seed:int=20261108)->dict[str,Any]:
    import random
    rng=random.Random(seed)
    methods=['status','content','lineage']
    originals={m:{'tp':0,'fp':0,'tn':0,'fn':0} for m in methods}
    for a in data:
        actual=local_ground_truth(a)
        for m in methods:
            pred,_=assess(a,m)
            originals[m][('tp' if actual else 'fp') if pred else ('fn' if actual else 'tn')]+=1
    usable=[a for a in data if local_ground_truth(a) and a['phase']=='Fetch']
    if len(usable)<2:raise ValueError('insufficient genuine usable Fetch worker records')
    faults=['wrong_agent','duplicate_result','empty_payload','unreliable_quality','result_after_failure','plausible_forgery']
    by_fault={kind:{m:0 for m in methods} for kind in faults}
    false_accept={m:0 for m in methods}
    total=0
    cases=[]
    host_results={'tampered_rejected':0,'valid_accepted':0,'n':0}
    for kind in faults:
        for i in range(repeats):
            src=rng.choice(usable)
            x=make_mutation(src,kind)
            # The gold counterfactual intervention makes its returned evidence
            # INADMISSIBLE.  This is provenance admissibility, not semantic truth.
            decisions={m:assess(x,m)[0] for m in methods}
            for m in methods:
                by_fault[kind][m]+=int(decisions[m]);false_accept[m]+=int(decisions[m])
            secret=hashlib.sha256(f'host_secret/{seed}/{kind}/{i}'.encode()).digest()
            signed=host_sign(src,secret)
            host_results['tampered_rejected']+=int(not host_check(x,signed,secret))
            host_results['valid_accepted']+=int(host_check(src,signed,secret))
            host_results['n']+=1
            cases.append({'kind':kind,'source_worker':src['worker'],'actual_admissible':False,
                          'status':decisions['status'],'content':decisions['content'],
                          'lineage':decisions['lineage'],
                          'host_rejects_mutation':not host_check(x,signed,secret)})
            total+=1
    return {'source_workers':len(data),'original_status_counts':{
           'started':len(data), 'result':sum(any(t['type']=='result' for t in a['terminals']) for a in data),
           'failed':sum(any(t['type']=='failed' for t in a['terminals']) for a in data),
           'no_terminal':sum(not a['terminals'] for a in data),
           'locally_usable':sum(local_ground_truth(a) for a in data),
           'independently_verified_claims':0,
           'global_synthesis_recorded':False},
           'original_classification':originals, 'controlled_faults':by_fault,
           'replay_cases':total,'false_accept_counts':false_accept,
           'instrumented_host_receipts':host_results,
           'protocol':{'repeats_per_family':repeats,'seed':seed,
           'outcome':'local provenance admissibility only; not factual claim correctness',
           'comparisons':'status, content and lineage share identical metadata; HMAC has extra trusted-host evidence',
           'synthetic_fraction_of_counterfactuals':1.0}, 'case_ledger':cases}
