import argparse, re, math, collections, json
from index import load, embed, unpack, batches, PROMPT, ROOT, FILES, COURSE, PROFILE, DIM

STOP=set('a the from and if with how when why one two is it into by on or are where at in can for which do of that its as what we this be an has to but only all i s than more no will use have used may time also most any about e g not page pages memory cache data lecture example'.split())
LEX={'캐시':'cache caches','메모리':'memory','페이지':'page pages','교체':'replacement replace','운영체제':'os',
     '주소':'address','변환':'translation translations','지역성':'locality','물리':'physical','가상':'virtual',
     '공유':'sharing shared','프로세스':'process processes','참조':'reference','비트':'bit bits',
     '복사':'copy','테이블':'table tables','블록':'block blocks','접근':'access','할당':'allocate allocation',
     '스래싱':'thrashing','디스크':'disk','파일':'file files','포인터':'pointer','쓰기':'write','쓰는':'write',
     '요구 페이징':'demand paging','저장':'storage store','폴트':'fault','읽기':'read','적중':'hit','미스':'miss'}
def tokens(s):
    return re.findall('[a-z][a-z0-9]+|[0-9]+[a-z]+',s.lower())
def query_terms(q):
    return set(tokens(q)+[w for k,v in LEX.items() if k in q for w in v.split()])-{'and','or','in','on','at','the','of','is','for','how','what','why'}
def query_vectors(queries):
    items=list(dict.fromkeys(queries))
    return dict(zip(items,[unpack(v) for group in batches([PROMPT+q for q in items]) for v in embed(group)],strict=True))

def rrf(a,b):
    total=collections.Counter()
    for route in (a,b):
        for n,k in enumerate(route[:20],1): total[k]+=1/(60+n)
    return sorted(total,key=lambda k:(-total[k],k))

def lexical(words,docs):
    if not docs:return []
    avg=sum(d.total() for d in docs.values())/len(docs) or 1
    scores=collections.Counter()
    for w in sorted(words):
        matched={k:d[w] for k,d in docs.items() if w in d}
        idf=math.log((len(docs)+1)/(len(matched)+0.5))
        for k,count in matched.items():
            scores[k]+=idf*count*2.2/(count+1.2*(.25+.75*docs[k].total()/avg))
    return sorted(scores,key=lambda k:(-scores[k],k))

def compare(q):
    return bool(re.search(r'두\s*(강의|수업|과목)|캐시와\s*운영체제|컴퓨터구조와\s*운영체제',q))

class Search:
    def __init__(self):
        self.pages,self.vec=load()
        self.docs={k:collections.Counter(tokens(p['body'])) for k,p in self.pages.items() if k in self.vec and not p['short']}
    def search(self,q,vector,scope,anchor=None):
        scope=set(scope)
        if not scope or not scope<=FILES.keys(): raise ValueError('Invalid scope')
        if anchor and (anchor[0] not in scope or anchor not in self.docs): raise ValueError('Anchor outside scope or too short')
        ids=[k for k in self.docs if k[0] in scope and (not anchor or k[0]!=anchor[0])]
        words=query_terms(q) if not anchor else set(self.docs[anchor])-STOP
        sim={k:math.sumprod(vector,self.vec[k]) for k in ids}
        def rank(keys):
            a=lexical(words,{k:self.docs[k] for k in keys})[:20]
            v=sorted(keys,key=lambda k:(-sim[k],k))[:20]
            return a,v,rrf(a,v)
        a,v,b=rank(ids)
        reason=''
        c=b[:5]
        d=v[:5]
        if compare(q) and not anchor:
            groups=[[k for k in ids if COURSE[k[0]]==g] for g in dict.fromkeys(COURSE.values())]
            sides=[rank(group)[2] for group in groups]
            if not all(sides): reason='두 과목 중 한쪽이 범위에 없음'
            else:
                # Reserve the best evidence from each subject before global fill.
                c=list(dict.fromkeys([s[0] for s in sides]+b))[:5]
                d=list(dict.fromkeys([max(group,key=sim.get) for group in groups]+v))[:5]
                if min(max(sim[k] for k in group) for group in groups)<.45: reason='한쪽의 유사도가 낮음'
        elif not anchor and max(sim.values(),default=-1)<.45:
            reason='유사도가 낮아 근거 보류'
        if reason:c,d=[],[]
        routes={'A':a[:5],'V':v[:5],'B':b[:5],'C':c,'D':d}
        if anchor:
            pool=b[:20]
            chosen={}
            for k in pool:
                chosen.setdefault(k[0],k)
            routes['links']=list(chosen.values())[:3]
        hits={k:dict(cos=round(sim[k],4),lex=a.index(k)+1 if k in a else None,vec=v.index(k)+1 if k in v else None) for k in set(sum(routes.values(),[]))}
        return dict(routes=routes,hits=hits,reason=reason)
    def links(self,k,scope='CVPR'):
        return self.search('',self.vec[k],scope,k)['routes']['links']

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('q')
    parser.add_argument('--mode',choices='AVBCD',default='D')
    parser.add_argument('--scope',default='CVPR')
    parser.add_argument('--page',help='Add allowed current page as context, e.g. C50')
    args=parser.parse_args()
    engine=Search()
    q=args.q
    if args.page:
        if args.page[0] not in args.scope:parser.error('현재 페이지가 범위 밖입니다')
        q+='\nCurrent slide: '+engine.pages[args.page]['body']
    result=engine.search(q,query_vectors([q])[q],args.scope)
    print((result['reason'] if args.mode in 'CD' else '') or '검색 후보 · 원문 확인 필요')
    for k in result['routes'][args.mode]:
        p=engine.pages[k]
        print(k,p['file'],p['page'],result['hits'][k],p['body'][:235])
