import time, json, collections, math
from search import ROOT, PROFILE, Search, FILES, query_vectors
e=Search()
items=[]
counts=collections.Counter()
for row in (ROOT/'cases.tsv').read_text().splitlines():
    kind,scope,gold,q=row.split('\t')
    groups=[] if gold=='-' else [g.split(',') for g in gold.split('/')]
    for g in groups:
        assert all(k in e.docs and k[0] in scope for k in g)
    counts[kind]+=1
    items.append(dict(kind=kind,scope=scope,gold=groups,q=q))
assert list(counts.values())==[10]*4
start=time.perf_counter()
vec=query_vectors([x['q'] for x in items])
elapsed=time.perf_counter()-start
print(len(vec),'unique queries in',round(elapsed,2),'s')
for x in items:
    x.update(e.search(x['q'],vec[x['q']],x['scope']))
    for ids in x['routes'].values():
        assert len(ids)<=5 and all(i[0] in x['scope'] for i in ids)
    x['pass']={m:all(set(g)&set(hit) for g in x['gold']) if x['gold'] else not hit for m,hit in x['routes'].items()}
    if x['gold']:
        full=e.search(x['q'],vec[x['q']],'CVPR')
        full['pass']={m:all(set(g)&set(hit) for g in x['gold']) for m,hit in full['routes'].items()}
        x['full']=full
    print(x['kind'],x['q'][:14],''.join(m if ok else '-' for m,ok in x['pass'].items()),x['routes']['B'][:3],x['hits'][x['routes']['V'][0]]['cos'],x['reason'])
summary={k:{m:sum(x['pass'][m] for x in items if x['kind']==k) for m in 'AVBCD'} for k in counts}
wide={k:{m:sum(x['full']['pass'][m] for x in items if x['kind']==k) for m in 'AVBCD'} for k in counts if k!='missing'}
print(summary,wide)
links={k:e.links(k) for k in e.docs}
for k,ids in links.items():
    assert k[0] not in [i[0] for i in ids] and len({i[0] for i in ids})==len(ids)
for k in ['C50','R12','V27','P18','P41','V68','R25']:print(k,links[k])
for v in e.vec.values():
    assert abs(math.hypot(*v)-1)<1e-5
report=dict(wide=wide,profile=PROFILE,files=FILES,pages=e.pages,summary=summary,cases=items,links=links)
raw=json.dumps(report,ensure_ascii=False)
(ROOT/'results.json').write_text(raw)
if (ROOT/'report.html.in').exists():
    (ROOT/'report.html').write_text((ROOT/'report.html.in').read_text().replace('/*DATA*/',raw.replace('<','\\u003c')))
