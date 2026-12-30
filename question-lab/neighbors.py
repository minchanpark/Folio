"""Compare the semantic route to positional retrieval and a mixed candidate pool."""
from infer import model, RANK, JUDGE, Pipeline
from models import DATA,BASE,sha
from corpus import pages
import time,json
def near(data,page):
    if not page:return []
    row=data[page]
    def distance(k):
        d=data[k]['page']-row['page']
        return (abs(d),d<0)
    return sorted((k for k,r in data.items() if r['doc']==row['doc'] and k!=page and len(r['text'])>=45),key=distance)[:8]

def supplement(pipe,x):
    context=near(pipe.data,x['page'])
    x.setdefault('routes',{})['N']=context
    if x['plan']['action']!='search':return
    semantic=x['pool']
    # Four closest pages plus four semantic candidates. Avoid positional clues in the judge input.
    pool=list(dict.fromkeys(context[:4]+semantic))[:8]
    pool.sort(key=lambda k:__import__('hashlib').sha256(k.encode()).digest())
    payload=dict(student=x['visible'],hypothesis=x['plan']['query'],passages={str(i+1):pipe.data[k]['text'][:650] for i,k in enumerate(pool)})
    start=time.monotonic()
    ranked=pipe.call(JUDGE,payload,RANK)
    x['extra_s']=round(time.monotonic()-start,3)
    x['routes']['E']=list(dict.fromkeys([pool[n-1] for n in ranked['ranking'] if 1<=n<=len(pool)]+pool))
    x['mixed_concept']=ranked['concept']
    x['mixed_pool']=pool
    print(x['id'],ranked['concept'],x['routes']['E'][:2],flush=True)

if __name__=='__main__':
    result=json.loads((DATA/'predictions.json').read_text())
    assert result['corpus']==sha(DATA/'pages.json') and result['questions']==sha(BASE/'questions.tsv')
    with model() as call:
        pipe=Pipeline(call)
        for x in result['rows']:supplement(pipe,x)
    (DATA/'mixed.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
