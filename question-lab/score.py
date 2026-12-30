"""Only this script reads the grading keys. No inference here."""
from models import BASE,DATA,sha
from corpus import pages
import json,re,statistics
def normalize(t):
    return ' '+re.sub('[^0-9a-z]+',' ',t.lower()).strip()+' '
def match(pred,aliases):
    return any(normalize(term) in normalize(pred) or normalize(term+'s') in normalize(pred) for term in aliases)
def read(name,questions):
    d=json.loads((DATA/name).read_text())
    assert d['corpus']==sha(DATA/'pages.json') and d['questions']==sha(BASE/questions)
    return d['rows']
def grade(rows,file,transfer=False):
    raw=(BASE/file).read_text().strip().splitlines()
    key={i:(g.split(','),a.split('|')) for i,g,a in (l.split('\t') for l in raw)}
    assert len(rows)==len(key)==len(raw) and set(key)=={x['id'] for x in rows}
    for x in rows:
        i=x['id']
        gold,aliases=key[i]
        x['gold']=gold if gold!=['-'] else []
        x['aliases']=aliases if x['gold'] else []
        x['type']='other' if transfer else 'local' if x['gold'] else 'vague'
        x['decision_ok']=(x['plan']['action']=='search')==bool(x['gold'])
        x['concepts']={'C':x['plan']['concept'],'D':x.get('concept',''),'E':x.get('mixed_concept',''),'F':x.get('verification',{}).get('concept','')}
        x['matches']={m:match(c,x['aliases']) for m,c in x['concepts'].items()}
        x['pos']={}
        for mode,ids in x.get('routes',{}).items():
            assert x['page'] not in ids and len(set(ids))==len(ids)
            if transfer:assert all(s[0].isdigit()!=x['page'][0].isdigit() for s in ids)
            x['pos'][mode]=next((n for n,k in enumerate(ids,1) if k in gold),99)
    return rows
def summary(rows,modes):
    return {m:dict(top1=sum(x['pos'].get(m,99)==1 for x in rows),top5=sum(x['pos'].get(m,99)<=5 for x in rows),
                   concept=sum(x['matches'][m] for x in rows) if m in 'CDEF' else None,
                   joint=sum(x['matches'][m] and x['pos'].get(m,99)<=5 for x in rows) if m in 'CDEF' else None)
            for m in modes}
if __name__=='__main__':
    rows=read('mixed_verified.json','questions.tsv')
    baseline=read('base.json','questions.tsv')
    for x in rows:x['routes'].update(baseline[x['id']])
    grade(rows,'rubric.tsv')
    answer=[x for x in rows if x['gold']]
    result=dict(local=summary(answer,'ABCNDEF'))
    print(result)
    for x in answer:print(x['id'],[x['pos'].get(m,99) for m in 'ABCNDE'],''.join(m for m in 'CDEF' if x['matches'][m]),x['concepts']['E'])
    other=read('transfer_verified.json','transfer.tsv')
    cross=read('cross_base.json','transfer.tsv')
    for x in other:x.setdefault('routes',{}).update(cross[x['id']])
    grade(other,'transfer-key.tsv',True)
    result['other']=summary(other,'ABCDF')
    print(result['other'])
    for x in other:print(x['id'],x['pos'],x['concepts']['D'],x['matches']['D'])
    rows+=other
    print('decisions',sum(x['decision_ok'] for x in rows),len(rows))
    p=pages()
    assert all(k in p and k!=x['page'] for x in rows for k in x['gold'])
    payload=dict(rows=rows,results=result,docs=p)
    raw=json.dumps(payload,ensure_ascii=False)
    (BASE/'evaluation.json').write_text(raw)
    if (BASE/'view.html.in').exists():(BASE/'report.html').write_text((BASE/'view.html.in').read_text().replace('/*DATA*/',raw.replace('<','\\u003c')))
