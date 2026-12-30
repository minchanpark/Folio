from infer import Pipeline,model
from models import DATA,BASE,sha
import json
def same(a,b):return a.split(':')[0][0].isdigit()==b.split(':')[0][0].isdigit()
def other(pipe,page):
    mask=[not same(k,page) for k in pipe.keys]
    pipe.keys=[k for k,ok in zip(pipe.keys,mask) if ok]
    pipe.matrix=pipe.matrix[mask]
if __name__=='__main__':
    rows=[]
    with model() as call:
        for prefix in (True,False):
            group=[]
            for line in (BASE/'transfer.tsv').read_text().splitlines():
                i,p,h,q=line.split('\t')
                if p[0].isdigit()==prefix: group.append(dict(id=i,page=p,prior='',q=q))
            pipe=Pipeline(call)
            other(pipe,group[0]['page'])
            rows+=pipe.run(group)
    (DATA/'transfer.json').write_text(json.dumps(dict(rows=rows,questions=sha(BASE/'transfer.tsv'),corpus=sha(DATA/'pages.json')),ensure_ascii=False))
