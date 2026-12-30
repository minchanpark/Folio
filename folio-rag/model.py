from pathlib import Path
from hashlib import sha256
import subprocess

ROOT = Path(__file__).resolve().parent
DATA = ROOT/'data'
DATA.mkdir(exist_ok=True)
NAME = 'Qwen3-Embedding-4B-Q5_K_M.gguf'
REV = 'f4602530db1d980e16da9d7d3a70294cf5c190be'
SHA = '9fd05563211c2d69d74abb8769fa92983a102d11575b2517a119b0037dff217c'
MODEL = DATA/NAME
def digest(path):
    h = sha256()
    with path.open('rb') as f:
        while block := f.read(2**20):
            h.update(block)
    return h.hexdigest()

def fetch():
    part = MODEL.with_suffix('.part')
    if not MODEL.exists():
        subprocess.run(['curl','-fLsS','--retry','4','-C','-','-o',part,
            f'https://huggingface.co/Qwen/Qwen3-Embedding-4B-GGUF/resolve/{REV}/{NAME}'], check=True)
        if digest(part) != SHA: raise ValueError('wrong model checksum')
        part.replace(MODEL)
    elif digest(MODEL) != SHA: raise ValueError('wrong model checksum')
    print('Verified',NAME,flush=True)

if __name__ == '__main__': fetch()
