from index import ROOT, load, SRC, subprocess, DATA
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
def preview(p):
    out=DATA/'slides'/p['rev']
    out.mkdir(parents=True,exist_ok=True)
    prefix=out/str(p['page'])
    if not prefix.with_suffix('.jpg').exists():
        jpg=subprocess.check_output(['pdftoppm','-singlefile','-jpeg','-jpegopt','quality=88','-scale-to','1100','-f',str(p['page']),SRC/p['file']])
        if not jpg.endswith(b'\xff\xd9'): raise ValueError(prefix)
        prefix.with_suffix('.jpg').write_bytes(jpg)
if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool: list(pool.map(preview,load()[0].values()))
