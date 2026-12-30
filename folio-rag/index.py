"""Local, single-user Folio retrieval lab. Physical PDF page = one passage."""
import json, sqlite3, re, math, time, tempfile, struct, secrets, os
from model import DATA, ROOT, MODEL, SHA, digest, fetch, subprocess, sha256

FILES = {'C':'09-caches.pdf','V':'10-virtual-memory.pdf','P':'paging.pdf','R':'replace.pdf'}
COURSE = dict(C='컴퓨터구조',V='컴퓨터구조',P='운영체제',R='운영체제')
SRC = ROOT.parent / 'sources'
DB = DATA/'folio.sqlite'
DIM = 768
PIPE = 'poppler-layout-ocr-v1'
PROFILE = f'{SHA}:last:{DIM}:v1'
PROMPT = 'Instruct: Given a student question, retrieve relevant English lecture slides that answer the question.\nQuery: '
def extract(file, rev, key):
    raw = subprocess.check_output(['pdftotext','-layout','-enc','UTF-8',file,'-']).decode().split('\f')
    if raw[-1].strip()=='': raw.pop()
    count = int(re.search(rb'Pages:\s+(\d+)',subprocess.check_output(['pdfinfo',file]))[1])
    if count!=len(raw): raise ValueError(file)
    for num, page in enumerate(raw,1):
        lines = [' '.join(x.split()) for x in page.splitlines() if x.strip()]
        if lines and re.fullmatch(r'(?:.*CSE 120.*\s)?\d+',lines[-1]): lines.pop()
        content = '\n'.join(lines)
        method='pdf'
        if len(content)<20:
            img = subprocess.check_output(['pdftoppm','-scale-to','1800','-png','-singlefile','-f',str(num),file])
            ocr = subprocess.run(['tesseract','stdin','stdout','-l','eng'],input=img,check=True,capture_output=True).stdout.decode().strip()
            if len(ocr) > max(80,len(content)*2):
                content, method = ocr,'ocr'
        title = content.split('\n')[0][:100]
        yield dict(id=key+str(num),file=file.name,rev=rev,page=num,title=title,body=content,method=method,short=len(content)<45)

def pack(v):
    if len(v)!=2560: raise ValueError('Unexpected dimension')
    norm=math.hypot(*v[:DIM])
    if not math.isfinite(norm) or not norm: raise ValueError('Invalid embedding')
    return struct.pack(f'<{DIM}f',*(n/norm for n in v[:DIM]))

def unpack(b): return struct.unpack(f'<{DIM}f',b)

def embed(texts):
    """Process batches with no server, network, or API credentials."""
    with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=DATA) as f:
        sep='---'+secrets.token_hex(12)+'---'
        f.write(sep.join(texts)); f.flush()
        cmd=['llama-embedding','-m',MODEL,'--pooling','last','-c','8192','-b','8192','-ub','8192',
             '--embd-output-format','array','--embd-separator',sep,'--no-escape','-f',f.name]
        p=subprocess.run(cmd,capture_output=True)
        if p.returncode: raise RuntimeError(p.stderr.decode()[-1400:])
        result=json.loads(p.stdout)
        if len(result)!=len(texts): raise RuntimeError('Missing embedding')
        return [pack(v) for v in result]

def batches(items):
    group=[]
    for text in items:
        if group and (len(group)>=16 or sum(len(t.encode()) for t in group)+len(text.encode())>7700):
            yield group
            group=[]
        group.append(text)
    if group: yield group

def build():
    files={k:digest(SRC/f) for k,f in FILES.items()}
    db=sqlite3.connect(DB)
    db.executescript('''
    CREATE TABLE IF NOT EXISTS pages(id TEXT PRIMARY KEY, meta TEXT, vec BLOB, profile TEXT, pipeline TEXT);
    CREATE TABLE IF NOT EXISTS cache(hash TEXT PRIMARY KEY, vec BLOB);
    ''')
    prev={k:(json.loads(m),v) for k,m,v in db.execute('SELECT id,meta,vec FROM pages WHERE profile=? AND pipeline=?',(PROFILE,PIPE))}
    pages=[]
    for k,f in FILES.items():
        old=[p for i,(p,v) in prev.items() if i[0]==k and p['rev']==files[k]]
        pages.extend(old or extract(SRC/f,files[k],k))
    print('PDF:',len(pages),'OCR:',[p['id'] for p in pages if p['method']=='ocr'],'short:',[p['id'] for p in pages if p['short']],flush=True)
    def cache_key(s): return sha256((PROFILE+s).encode()).hexdigest()
    texts=list(dict.fromkeys(p['body'] for p in pages if p['body']))
    vectors={s:row[0] for s in texts if (row:=db.execute('SELECT vec FROM cache WHERE hash=?',(cache_key(s),)).fetchone())}
    missing=[s for s in texts if s not in vectors]
    print('New embeddings:',len(missing),flush=True)
    t=time.monotonic()
    for batch in batches(missing):
        out=embed(batch)
        vectors.update(zip(batch,out))
        with db:
            db.executemany('INSERT OR REPLACE INTO cache VALUES (?,?)',[(cache_key(s),b) for s,b in zip(batch,out)])
        print(len(vectors),'/',len(texts),round(time.monotonic()-t,2),'s',flush=True)
    if any(digest(SRC/FILES[k])!=h for k,h in files.items()): raise RuntimeError('PDF changed during indexing')
    with db:
        db.execute('DELETE FROM pages')
        db.executemany('INSERT INTO pages VALUES(?,?,?,?,?)',[(p['id'],json.dumps(p,ensure_ascii=False),vectors.get(p['body']),PROFILE,PIPE) for p in pages])
        db.execute('CREATE TEMP TABLE keep(hash TEXT PRIMARY KEY)')
        db.executemany('INSERT INTO keep VALUES(?)',[(cache_key(s),) for s in texts])
        db.execute('DELETE FROM cache WHERE hash NOT IN (SELECT hash FROM keep)')
    db.close()

def load():
    hashes={k:digest(SRC/f) for k,f in FILES.items()}
    with sqlite3.connect(DB) as db:
        rows=list(db.execute('SELECT id,meta,vec FROM pages WHERE profile=? AND pipeline=?',(PROFILE,PIPE)))
    pages={k:json.loads(m) for k,m,v in rows}
    if {k[0]:p['rev'] for k,p in pages.items()}!=hashes: raise RuntimeError('Stale index. Run python3 index.py')
    return pages,{k:unpack(v) for k,m,v in rows if v}

if __name__=='__main__':
    fetch()
    build()
