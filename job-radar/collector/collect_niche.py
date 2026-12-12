"""Monitor explicitly verified niche employer career pages."""
import hashlib,re
from bs4 import BeautifulSoup
from collect_alfalaval import SESSION,SUPABASE_URL,ANON_KEY,INGEST_SECRET
def ingest(company,title,url,desc,req,tags):
    job=dict(company=company,title=title,location="苏州",salary="",category="订单管理/处理",tags=tags,description=desc[:4500],requirements=req[:4500],published_at=None,source_url=url,apply_url=url,source_name=company+" 官方招聘",status="active",is_verified=True,content_hash=hashlib.sha256((company+"|"+title+"|"+url).encode()).hexdigest())
    r=SESSION.post(SUPABASE_URL+"/functions/v1/ingest-job",headers={"apikey":ANON_KEY,"x-job-radar-ingest-secret":INGEST_SECRET},json=job,timeout=30)
    r.raise_for_status()
    print("Ingested",company,title,flush=True)
def speedgoat():
    url="https://speedgoat.jobs.personio.com/job/2670489"
    r=SESSION.get(url,timeout=30);r.raise_for_status()
    s=BeautifulSoup(r.text,"html.parser");t=s.get_text(" ",strip=True)
    title="Operations & Administration Specialist"
    if not all(x.lower() in t.lower() for x in [title,"Suzhou","Apply for this job","Order Management"]): return
    desc=t.split("Key Responsibilities",1)[-1].split("Your Background",1)[0]
    req=t.split("Your Background",1)[-1].split("What We Offer",1)[0]
    ingest("Speedgoat（瑞士）",title,url,desc,req,["小众外企","苏州工业园区","企业官方招聘"])
def liya():
    url="https://liya.solutions/careers/"
    r=SESSION.get(url,timeout=30);r.raise_for_status()
    s=BeautifulSoup(r.text,"html.parser");t=s.get_text(" ",strip=True)
    for title,next_title in [("Solutions Assistant","Solutions Specialist"),("Solutions Specialist","Sourcing Engineer")]:
        marker=title+", Suzhou"
        if marker not in t: continue
        section=t.split(marker,1)[1].split(next_title+", Suzhou",1)[0]
        if "Apply" not in section or "HR@Liya.Solutions".lower() not in section.lower(): continue
        ingest("Liya Solutions（加拿大）",title,url,section,"详见官网；要求英语口语及书面沟通。",["小众外企","采购贸易","企业官方招聘"])
if __name__=="__main__":
    for fn in [speedgoat,liya]:
        try: fn()
        except Exception as e: print(fn.__name__,str(e),flush=True)
