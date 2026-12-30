from pathlib import Path
import hashlib, subprocess, os
BASE=Path(__file__).resolve().parent
DATA=BASE/'data'
DATA.mkdir(exist_ok=True)
EMB=BASE.parent/'folio-rag/data/Qwen3-Embedding-4B-Q5_K_M.gguf'
LLM=DATA/'Qwen3.5-4B-Q4_K_M.gguf'
REV='e87f176479d0855a907a41277aca2f8ee7a09523'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def setup():
    if not LLM.exists():
        part=LLM.with_suffix('.part')
        subprocess.run(['curl','-fsSL','--retry','3','-C','-','-o',part,f'https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/{REV}/{LLM.name}'],check=True)
        if sha(part)!='00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4':raise ValueError('Download checksum')
        part.replace(LLM)
    if sha(LLM)!='00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4' or sha(EMB)!='9fd05563211c2d69d74abb8769fa92983a102d11575b2517a119b0037dff217c':raise ValueError('Weights checksum')
    print('Weights OK',flush=True)
if __name__=='__main__':setup()
