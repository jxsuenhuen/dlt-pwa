"""Monitor reviewed public listings on Suzhou Industrial Park's O-HR job board.
Only ingest when company, size, date, location and application evidence match."""
from datetime import date
from role_filter import eligible
import hashlib,re
from bs4 import BeautifulSoup
from collect_alfalaval import SESSION,SUPABASE_URL,ANON_KEY,INGEST_SECRET

TARGETS=[]  # Manager and foreign-trade roles excluded by user preference
def collect(ident,company,title):
    url="https://www.o-hr.com/recruit/job/detail/"+ident
    r=SESSION.get(url,timeout=30);r.raise_for_status()
    t=BeautifulSoup(r.text,"html.parser").get_text(" ",strip=True)
    if not all(k in t for k in (company,title,"苏州工业园区","外商独资、外企办事处","投简历","订单","规模")):
        print("O-HR: missing verification evidence",ident);return
    if not re.search(r"规模\s*[：:]\s*0\s*[-–]\s*49",t): return
    m=re.search(r"(\d{4}/\d{1,2}/\d{1,2})\s*发布\s*[~～]\s*(\d{4}/\d{1,2}/\d{1,2})\s*截止",t)
    if not m: return
    def parse(s): return date(*map(int,s.split("/")))
    published,deadline=map(parse,m.groups())
    if deadline<date.today() or published>date.today(): return
    req=t.split("招聘条件（岗位要求）",1)[-1].split("工作内容（岗位职责）",1)[0]
    desc=t.split("工作内容（岗位职责）",1)[-1].split("基本信息",1)[0]
    if not req or not desc: return
    salary=re.search(r"(\d+(?:\.\d+)?\s*[~～\-]\s*\d+(?:\.\d+)?K)",t.split(title,1)[-1][:120],re.I)
    job=dict(company=company,title=title,location="苏州工业园区",salary=salary.group(1) if salary else "",category="订单管理/处理",tags=["小众外企","0–49人","圆才网企业招聘","外贸管理","英语口语要求高","截止 "+deadline.isoformat()],description=desc[:4500],requirements=req[:4500],published_at=published.isoformat(),source_url=url,apply_url=url,source_name="圆才网",status="active",is_verified=True,content_hash=hashlib.sha256(("ohr|"+ident).encode()).hexdigest())
    if not eligible(title,desc+req): return
    res=SESSION.post(SUPABASE_URL+"/functions/v1/ingest-job",headers={"apikey":ANON_KEY,"x-job-radar-ingest-secret":INGEST_SECRET},json=job,timeout=30)
    res.raise_for_status();print("Ingested O-HR",company,title,res.text[:250],flush=True)
if __name__=="__main__":
    for target in TARGETS:
        try: collect(*target)
        except Exception as e: print("O-HR source unavailable",target[0],str(e),flush=True)
