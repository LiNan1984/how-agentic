"""Create a deterministic synthetic dataset before any model scoring."""
from pathlib import Path
import hashlib
import json
import random

CATALOG = ['desk lamp', 'storage box', 'water bottle', 'notebook', 'keyboard', 'mouse',
           'phone stand', 'headphones', 'desk mat', 'travel mug', 'alarm clock', 'pencil case']
OPENINGS = ['I would like to return one item from this order.',
            'There are several items in my order. I only need to return one.',
            'Please help me arrange a return for part of this order.',
            'Can you check how to return one of the things I received?']

def build(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    rng = random.Random(2026112903)
    report = {'version': 'returns-scale-v3', 'source': 'Author-constructed synthetic orders and customer rules; no real customer data.',
              'seed': 2026112903, 'splits': {}, 'limitation': 'Splits have disjoint source orders but share generation templates and product vocabulary. Not a real-business generalization benchmark.'}
    all_ids = set()
    for split, count in [('train',3072), ('dev',192), ('test',384)]:
        rows=[]
        for i in range(count):
            branch=['submitted','reject','wait'][i%3]
            order_id='R-'+rng.randbytes(6).hex()
            assert order_id not in all_ids
            all_ids.add(order_id)
            names=rng.sample(CATALOG,rng.randint(2,4))
            items=[]
            for name in names:
                items.append({'item_id':'I-'+rng.randbytes(4).hex(), 'name':name,
                              'status':'delivered', 'days_since_delivery':rng.randint(1,5),
                              'return_window_days':rng.choice([7,14,30]), 'returnable':True})
            target=rng.choice(items)
            if branch=='reject':
                reason=rng.choice(['late','excluded','not_delivered'])
                if reason=='late': target['days_since_delivery']=target['return_window_days']+rng.randint(1,14)
                elif reason=='excluded': target['returnable']=False
                else: target['status']='shipped'
            # Distractor eligibility varies independently of the target branch.
            for item in items:
                if item is not target and rng.random()<0.4: item['returnable']=False
            rng.shuffle(items)
            rows.append({'case_id':'C-'+rng.randbytes(8).hex(), 'source_order_id':order_id,
                         'opening':rng.choice(OPENINGS), 'order':{'order_id':order_id,'items':items},
                         'customer':{'target_item_id':target['item_id'],'can_identify':branch!='wait'},
                         'evaluator':{'decision':branch}})
        rng.shuffle(rows)
        payload=''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows).encode()
        path=output/f'{split}.jsonl'
        if path.exists() and path.read_bytes()!=payload: raise RuntimeError(f'Refusing to replace dataset: {path}')
        path.write_bytes(payload)
        report['splits'][split]={'cases':count, 'branches':{key:sum(r['evaluator']['decision']==key for r in rows) for key in ['submitted','reject','wait']},
                                'sha256':hashlib.sha256(payload).hexdigest()}
    (output/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--output',default='data'); a=p.parse_args()
    print(json.dumps(build(a.output),ensure_ascii=False))
