"""A and B are always evaluated, even if an interpretation stage abstains."""
import json, numpy as np
from infer import inputs
from models import DATA, BASE, sha
from corpus import pages
from vectors import index,encode,INSTR
p=pages()
ids,v=index()
rows=inputs()
q={}
for x in rows:
    q[x['id']]=[x['q'],'\n'.join(t for t in (x['q'],x['prior'],p[x['page']]['text'] if x['page'] else '') if t)]
texts=list(dict.fromkeys(t for pair in q.values() for t in pair))
emb=dict(zip(texts,encode([INSTR+s for s in texts])))
out={}
for x in rows:
    out[x['id']]={m:[ids[j] for j in np.argsort(-(v@emb[s])) if ids[j]!=x['page']][:8] for m,s in zip('AB',q[x['id']])}
(DATA/'base.json').write_text(json.dumps(dict(rows=out,corpus=sha(DATA/'pages.json'),questions=sha(BASE/'questions.tsv'))))
