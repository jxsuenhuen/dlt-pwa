"""Discover recent, small foreign employer listings from public O-HR pages."""
from datetime import date,timedelta
from urllib.parse import urljoin,urlparse
import os
from browser_ohr import merge
import hashlib,re,time
from bs4 import BeautifulSoup
from collect_alfalaval import SESSION,SUPABASE_URL,ANON_KEY,INGEST_SECRET
from role_filter import eligible,niche_employer

BASE="https://www.o-hr.com"
KEYWORDS=["订单","SAP","ERP","商务助理","销售助理","订单专员","客服专员","采购助理","运营专员","供应链助理","供应链专员","物流协调","Supply Chain Assistant","assistant","specialist"]
TITLE=re.compile(r"订单|SAP|ERP|助理|专员|跟单|assistant|specialist|coordinator",re.I)
class RateLimited(Exception): pass

def page(url,params=None):
    r=SESSION.get(url,params=params,timeout=25)
    if r.status_code==429: raise RateLimited("HTTP 429; stop until next scheduled run")
    r.raise_for_status()
    return BeautifulSoup(r.text,"html.parser")
def compact(t): return re.sub(r"\s+"," ",t).strip()
def parse(s):
    return date(*map(int,s.split("/")))
def discover():
    links={}
    for keyword in KEYWORDS:
        try:
            soup=page(BASE+"/recruit/job/list",{"keywords":keyword})
            for a in soup.select("a[href]"):
                href=urljoin(BASE,a["href"])
                p=urlparse(href)
                title=compact(a.get_text(" ",strip=True))
                if p.hostname not in ("www.o-hr.com","o-hr.com") or not re.fullmatch(r"/recruit/job/detail/[A-Za-z0-9_-]+",p.path): continue
                if TITLE.search(title) and not re.search(r"经理|外贸|主管|总监|校招|实习",title):
                    links[p.path.rsplit("/",1)[-1]]=title
            print("O-HR search",keyword,"cumulative candidates",len(links),flush=True)
            time.sleep(2)
        except RateLimited as e:
            print("O-HR search stopped:",str(e),flush=True);return None
        except Exception as e: print("O-HR search unavailable",keyword,str(e),flush=True)
    return links
def collect(ident,title,rendered=False):
    url=BASE+"/recruit/job/detail/"+ident
    soup=page(url);t=compact(soup.get_text(" ",strip=True))
    if rendered:
        heading=t.split("工作性质",1)[0][:600]
        if title not in heading or re.search(r"职位已关闭|停止招聘|职位已过期|已下架|已招满",t.split("相似职位",1)[0]):return False
    # All evidence is restricted to the actual posting before related vacancies.
    main=t.split("相似职位",1)[0]
    if not all(k in main for k in ("外商独资、外企办事处","投简历","招聘条件","工作内容","公司名称")): return False
    if not re.search(r"规模\s*[：:]\s*(0\s*[-–]\s*49|50\s*[-–]\s*99|100\s*[-–]\s*199|100\s*[-–]\s*499|200\s*[-–]\s*499|200\s*[-–]\s*500)\s*人",main): return False
    size=re.search(r"规模\s*[：:]\s*([0-9\s\-–]+)\s*人",main).group(1).strip()
    m=re.search(r"(\d{4}/\d{1,2}/\d{1,2})\s*发布\s*[~～]\s*(\d{4}/\d{1,2}/\d{1,2})\s*截止",main)
    if not m:return False
    published,deadline=map(parse,m.groups())
    today=date.today()
    if deadline<today or not today-timedelta(days=30)<=published<=today:return False
    c=re.search(r"公司名称\s+(.+?)\s+所在地\s+(.+?)(?:\s+投资方|\s+所属行业)",main)
    loc=re.search(r"工作地点\s+(.+?)\s+招聘条件",main)
    if not c or not loc or "苏州" not in loc.group(1):return False
    company=c.group(1).strip();location=loc.group(1).strip()
    if len(company)>100 or len(location)>80:return False
    req=main.split("招聘条件（岗位要求）",1)[-1].split("工作内容（岗位职责）",1)[0]
    desc=main.split("工作内容（岗位职责）",1)[-1].split("公司介绍",1)[0].split("基本信息",1)[0]
    if not desc or not eligible(title,desc+req):return False
    if re.search(r"应届毕业生|20\d{2}届|校园招聘|实习生",title+" "+req):return False
    if re.search(r"外贸业务|外贸销售|开发海外客户|独立开发客户",desc):return False
    # Salary is taken only from the heading area, never company recommendations.
    heading=main.split("工作性质",1)[0].rsplit(title,1)[-1][:150]
    sal=re.search(r"(\d+(?:\.\d+)?)\s*[~～\-]\s*(\d+(?:\.\d+)?)\s*K(?:\*\d+月)?",heading,re.I)
    if sal and float(sal.group(2))<8:return False
    salary=sal.group(0) if sal else ""
    tags=["小众外企",size+"人","圆才网企业招聘","截止 "+deadline.isoformat()]
    if not niche_employer(company,tags): return False
    job=dict(company=company,title=title,location=location,salary=salary,category="订单管理/处理",tags=tags,description=desc[:4500],requirements=req[:4500],published_at=published.isoformat(),source_url=url,apply_url=url,source_name="圆才网",status="active",is_verified=True,content_hash=hashlib.sha256(("ohr|"+ident).encode()).hexdigest())
    r=SESSION.post(SUPABASE_URL+"/functions/v1/ingest-job",headers={"apikey":ANON_KEY,"x-job-radar-ingest-secret":INGEST_SECRET},json=job,timeout=30)
    r.raise_for_status();print("Ingested O-HR",company,title,r.text[:250],flush=True);return True
if __name__=="__main__":
    static=discover()
    if static is None: raise SystemExit(0)
    links=merge(static,os.getenv("OHR_RENDERED"))
    print("O-HR extra rendered IDs",len(links)-len(static),flush=True)
    queue=list(static.items())[:60]+[(k,v) for k,v in links.items() if k not in static]
    count=0
    for ident,title in queue:
        try:count+=bool(collect(ident,title,ident not in static));time.sleep(2)
        except RateLimited as e:
            print("O-HR detail scan stopped:",str(e),flush=True);break
        except Exception as e:print("O-HR detail unavailable",ident,str(e),flush=True)
    print("O-HR discovery summary",len(links),"candidates;",count,"accepted",flush=True)
