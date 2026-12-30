"""Independently compute raw and context baselines, including any abstentions."""
from models import BASE,DATA,sha
from transfer import same
from corpus import pages
from vectors import INSTR,encode,index,np
import json
ids,matrix=index()
p=pages()
items=[line.split('\t') for line in (BASE/'transfer.tsv').read_text().splitlines()]
vec=encode([INSTR+s for _,page,_,q in items for s in (q,q+'\n'+p[page]['text'])])
result={}
for n,(i,page,h,q) in enumerate(items):
    result[i]={m:[ids[j] for j in np.argsort(-(matrix@vec[2*n+k])) if not same(ids[j],page)][:8] for k,m in enumerate('AB')}
(DATA/'cross_base.json').write_text(json.dumps(dict(rows=result,questions=sha(BASE/'transfer.tsv'),corpus=sha(DATA/'pages.json'))))
