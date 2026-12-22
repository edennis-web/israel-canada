import json,re,hashlib,datetime as dt,sys
from collections import Counter
L=json.load(open('rel.json'))
T={'S':'sales','D':'deals','H':'hotels','F':'capital','P':'planning','M':'mgmt','U':'urban','B':'brand'}
cls={}
for c in open('cls.txt').read().strip().split('|'):
  i,s,t=c.split(); cls[int(i)]=(s,[T[x] for x in t])
PUB={'Globes - Israel Business News':'Globes (English)','www.ice.co.il':'אייס','ice.co.il':'אייס','www.ias.co.il':'IAS','Yahoo! Finance Canada':'Yahoo Finance','מועדון הכדורגל מכבי תל אביב':'מכבי תל אביב','The Jerusalem Post':'Jerusalem Post'}
EN=set(['Globes (English)','Jerusalem Post','CTech','Yahoo Finance','Hotel Investment Today'])
M=[]
for i,m in enumerate(L):
  if i not in cls: continue
  s,tp=cls[i]
  lab={'+':'positive','++':'positive','0':'neutral','-':'negative','--':'negative'}[s]
  sc={'+':0.6,'++':1,'0':0,'-':-0.6,'--':-1}[s]
  pub=PUB.get(m['publisher'],m['publisher'])
  title=re.sub(r'\s+-\s+(שוק ההון|נדל"ן|תיירות ותעופה)\s+-\s+TheMarker$','',m['title'])
  d=dt.datetime.fromisoformat(m['publishedAt']).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
  M.append(dict(id=hashlib.sha1(m['url'].encode()).hexdigest()[:16],sourceId='google-news-he',publisher=pub,sourceType='news',
    title=title,url=m['url'],publishedAt=d,author='',kind=None,topics=tp[:2],
    sentiment=dict(label=lab,score=sc,confidence=0.9 if len(s)==2 else 0.7,method='claude-headline-review',terms=[])))
M.sort(key=lambda m:m['publishedAt'])
# daily
f=dt.date.fromisoformat(M[0]['publishedAt'][:10]); t=dt.date.fromisoformat(M[-1]['publishedAt'][:10])
byd={}
for m in M: byd.setdefault(m['publishedAt'][:10],[]).append(m)
daily=[]
d=f
while d<=t:
  k=d.isoformat(); l=byd.get(k,[]); c=Counter(x['sentiment']['label'] for x in l)
  daily.append(dict(date=k,total=len(l),positive=c['positive'],neutral=c['neutral'],negative=c['negative'])); d+=dt.timedelta(1)
peaks=sorted([(k,v) for k,v in byd.items() if len(v)>=4],key=lambda x:x[0])
for k,v in peaks: print(k,len(v),Counter(x['sentiment']['label'] for x in v).most_common(),v[0]['title'][:70])
json.dump(dict(M=M,daily=daily),open('stage.json','w'),ensure_ascii=False)
print(len(M),Counter(m['sentiment']['label'] for m in M))
