from http.server import BaseHTTPRequestHandler, HTTPServer
from search import Search, ROOT, query_vectors, json
from index import load
import re

HOST='127.0.0.1'
PORT=8765
ADDR=f'{HOST}:{PORT}'
engine=Search()
if engine.pages!=json.loads((ROOT/'results.json').read_text())['pages']:
    raise ValueError('Rebuild the report first')
class Handler(BaseHTTPRequestHandler):
    def reply(self,mime,raw):
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def do_GET(self):
        if self.headers.get('Host')!=ADDR:return self.send_error(403)
        if self.path=='/':return self.reply('text/html; charset=utf-8',(ROOT/'report.html').read_bytes())
        if self.path in slides:return self.reply('image/jpeg',(ROOT/self.path[1:]).read_bytes())
        self.send_error(404)
    def do_POST(self):
        if self.headers.get('Host')!=ADDR or self.headers.get('Origin')!='http://'+ADDR or self.path!='/query':return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=8000:raise ValueError()
            x=json.loads(self.rfile.read(size))
            q=x['q'].strip()
            scope=x['scope']
            if not 0<len(q)<=500 or not re.fullmatch('[CVPR]{1,4}',scope):raise ValueError()
            if load()[0]!=engine.pages:raise ValueError()
            result=engine.search(q,query_vectors([q])[q],scope)
            self.reply('application/json',json.dumps(dict(result,q=q,scope=scope)).encode())
        except Exception:
            self.send_error(400)
slides={f"/data/slides/{p['rev']}/{p['page']}.jpg" for p in engine.pages.values()}
if __name__=='__main__':
    print('http://'+ADDR,flush=True)
    HTTPServer((HOST,PORT),Handler).serve_forever()
