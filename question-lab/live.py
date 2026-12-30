"""Local evaluation viewer and fresh queries. Runs with no evaluation labels in model prompts."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Lock
import json, sys, time
from models import BASE,DATA,sha
from infer import Pipeline,model
from neighbors import supplement
from verify import verify
from transfer import other
from corpus import pages

address='127.0.0.1:8766'
busy=Lock()
def predict(q,page,prior,selected,cross):
    start=time.monotonic()
    with model() as call:
        pipe=Pipeline(call)
        if cross:other(pipe,page)
        row=pipe.run([dict(id='live',q=q,page=page,prior=prior,selected=selected)])[0]
        if not cross:supplement(pipe,row)
        verify(pipe,row,cross)
    row['elapsed']=round(time.monotonic()-start,1)
    return row

class Handler(BaseHTTPRequestHandler):
    def send(self,body,ctype):
        self.send_response(200)
        self.send_header('Content-Type',ctype)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.headers.get('Host')!=address or self.path!='/':return self.send_error(404)
        self.send((BASE/'report.html').read_bytes(),'text/html; charset=utf-8')
    def do_POST(self):
        if self.headers.get('Host')!=address or self.headers.get('Origin')!='http://'+address or self.path!='/ask':return self.send_error(403)
        if not busy.acquire(blocking=False):return self.send_error(429)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<8000:raise ValueError()
            x=json.loads(self.rfile.read(n))
            p=x['page'] or None
            if p and p not in pages():raise ValueError()
            if x['cross'] and not p:raise ValueError()
            if not x['q'].strip() or any(len(x[k])>500 for k in ('q','prior','selected')):raise ValueError()
            if x['selected'] and (not p or x['selected'] not in pages()[p]['text']):raise ValueError()
            row=predict(x['q'],p,x['prior'],x['selected'],x['cross'])
            self.send(json.dumps(row).encode(),'application/json')
        except Exception as e:
            print(type(e).__name__,flush=True)
            self.send_error(400)
        finally:busy.release()
if __name__=='__main__':
    assert pages()==json.loads((BASE/'evaluation.json').read_text())['docs']
    server=ThreadingHTTPServer(('127.0.0.1',8766),Handler)
    print('http://'+address,flush=True)
    server.serve_forever()
