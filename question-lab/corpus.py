"""The sole study corpus is the PDF set in ../sources."""
import subprocess, re, json
from models import DATA, BASE, sha
SRC=BASE.parent/'sources'
def extract():
    rows={}
    for f in sorted(SRC.glob('*.pdf')):
        key=f.stem
        rev=sha(f)
        raw=subprocess.check_output(['pdftotext','-layout','-enc','UTF-8',f,'-']).decode().split('\f')
        if not raw[-1].strip():raw.pop()
        for i,s in enumerate(raw,1):
            lines=[' '.join(l.split()) for l in s.splitlines() if l.strip()]
            if lines and re.fullmatch(r'(?:.*CSE 120.*\s)?\d+',lines[-1]):lines.pop()
            body='\n'.join(lines)
            method='text'
            if len(body)<20:
                pic=subprocess.check_output(['pdftoppm','-scale-to','1800','-png','-singlefile','-f',str(i),f])
                ocr=subprocess.run(['tesseract','stdin','stdout','-l','eng'],input=pic,check=True,capture_output=True).stdout.decode().strip()
                if len(ocr)>80:body,method=ocr,'ocr'
            rows[f'{key}:{i}']=dict(doc=f.name,page=i,hash=rev,text=body,method=method)
    (DATA/'pages.json').write_text(json.dumps(rows,ensure_ascii=False))
    return rows
def pages():
    result=json.loads((DATA/'pages.json').read_text())
    if {x['doc']:x['hash'] for x in result.values()}!={p.name:sha(p) for p in SRC.glob('*.pdf')}:raise ValueError('Changed sources')
    return result
if __name__=='__main__':
    p=extract()
    print(len(p))
    for k,v in p.items():
        if v['page']==1:print(k)
        print(str(v['page'])+v['text'].split('\n')[0][:18],end=' ')
