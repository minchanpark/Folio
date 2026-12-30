import numpy as np
from models import EMB, DATA, sha
from corpus import pages
import json, subprocess, tempfile, secrets, hashlib
INSTR='Instruct: Retrieve the English lecture slide explaining the specific concept the student is asking about.\nQuery: '
def encode(texts):
    result=[]
    pending=list(texts)
    while pending:
        group=[pending.pop(0)]
        while pending and len(group)<24 and sum(len(t.encode()) for t in group+[pending[0]])<8000:
            group.append(pending.pop(0))
        sep=secrets.token_hex(20)
        with tempfile.NamedTemporaryFile('w',dir=DATA) as f:
            f.write(sep.join(group));f.flush()
            cmd=['llama-embedding','-m',EMB,'--pooling','last','--no-escape','--embd-output-format','array','--embd-separator',sep,'-c','8192','-ub','8192','-b','8192','-f',f.name]
            p=subprocess.run(cmd,capture_output=True)
            if p.returncode:raise RuntimeError(p.stderr.decode()[-700:])
            v=np.array(json.loads(p.stdout),dtype=np.float32)
            assert v.shape==(len(group),2560)
            result.append(v[:,:768])
    v=np.vstack(result)
    v/=np.linalg.norm(v,axis=1,keepdims=True)
    assert np.isfinite(v).all()
    return v
def index():
    data=pages()
    ids=[k for k,v in data.items() if len(v['text'])>=45]
    path=DATA/'vectors.npz'
    stamp=sha(DATA/'pages.json')+sha(EMB)
    if path.exists():
        with np.load(path) as r:
            if str(r['stamp'])==stamp:return ids,r['vectors']
    v=encode([data[k]['text'] for k in ids])
    np.savez(path,stamp=stamp,vectors=v)
    return ids,v
if __name__=='__main__':print(index()[1].shape)
