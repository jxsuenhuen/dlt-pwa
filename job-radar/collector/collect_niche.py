"""Monitor explicitly verified niche employer career pages."""
from role_filter import eligible,niche_employer
from listing_status import is_open_listing
import hashlib,re
from bs4 import BeautifulSoup
from collect_alfalaval import SESSION,SUPABASE_URL,ANON_KEY,INGEST_SECRET
def ingest(company,title,url,desc,req,tags,date=None,location="苏州"):
    job=dict(company=company,title=title,location=location,salary="",category="订单管理/处理",tags=tags,description=desc[:4500],requirements=req[:4500],published_at=date,source_url=url,apply_url=url,source_name=company+" 官方招聘",status="active",is_verified=True,content_hash=hashlib.sha256((company+"|"+title+"|"+url).encode()).hexdigest())
    if not niche_employer(company,tags) or not eligible(title,desc+" "+req):
        print("Excluded by role policy",title,flush=True);return
    r=SESSION.post(SUPABASE_URL+"/functions/v1/ingest-job",headers={"apikey":ANON_KEY,"x-job-radar-ingest-secret":INGEST_SECRET},json=job,timeout=30)
    r.raise_for_status()
    print("Ingested",company,title,flush=True)
def discovered_personio():
    import os
    for ident in set(os.getenv("PERSONIO_IDS","").split(",")):
        if not re.fullmatch(r"[0-9]{4,10}",ident) or ident=="2670489":continue
        url="https://speedgoat.jobs.personio.com/job/"+ident
        r=SESSION.get(url+"?language=en",timeout=20,allow_redirects=False)
        if r.status_code!=200:continue
        soup=BeautifulSoup(r.text,"html.parser")
        h=soup.find("h1")
        if not h:continue
        title=h.get_text(" ",strip=True)
        t=soup.get_text(" ",strip=True)
        if not re.search(r"\bSuzhou\b|苏州",t[:600],re.I) or len(title)>130:continue
        if not is_open_listing(t):
            print("Personio listing explicitly closed; skipped",ident,flush=True);continue
        if re.search(r"internship|business development",t,re.I):continue
        if not re.search(r"order (management|entry|processing|fulfillment|tracking)|customer orders",t,re.I):continue
        if not any("apply for this job" in a.get_text(" ",strip=True).lower() for a in soup.select("a[href],button:not([disabled])")):continue
        ingest("Speedgoat（瑞士）",title,url,t,"详见英文职位详情",["小众外企","企业官方招聘","浏览器发现"])

def speedgoat():
    url="https://speedgoat.jobs.personio.com/job/2670489"
    r=SESSION.get(url,timeout=30);r.raise_for_status()
    s=BeautifulSoup(r.text,"html.parser");t=s.get_text(" ",strip=True)
    title="Operations & Administration Specialist"
    if not all(x.lower() in t.lower() for x in [title,"Suzhou","Apply for this job","Order Management"]): return
    if not is_open_listing(t):
        print("Speedgoat listing explicitly closed; skipped",flush=True);return
    desc=t.split("Key Responsibilities",1)[-1].split("Your Background",1)[0]
    req=t.split("Your Background",1)[-1].split("What We Offer",1)[0]
    ingest("Speedgoat（瑞士）",title,url,desc,req,["小众外企","苏州工业园区","企业官方招聘"])
def liya():
    url="https://liya.solutions/careers/"
    r=SESSION.get(url,timeout=30);r.raise_for_status()
    s=BeautifulSoup(r.text,"html.parser");t=s.get_text(" ",strip=True)
    t=re.sub(r"\s+", " ", t).replace(" ,", ",")
    for title,next_title in [("Solutions Assistant","Solutions Specialist"),("Solutions Specialist","Sourcing Engineer")]:
        pattern=re.escape(title)+r"\s*,?\s*Suzhou\b"
        m=re.search(pattern,t,re.I)
        if not m: print("Liya missing title",title,flush=True); continue
        section=re.split(re.escape(next_title),t[m.end():],maxsplit=1,flags=re.I)[0]
        email=any("hr@liya.solutions" in a.get("href","").lower() for a in s.find_all("a",href=True)) or "hr@liya.solutions" in t.lower()
        if not re.search(r"\bApply\b",section,re.I) or not email: print("Liya missing application evidence",title,flush=True); continue
        tags=["小众外企","采购贸易","企业官方招聘","英语口语要求高"]
        if title=="Solutions Specialist": tags.extend(["供应商开发","技术图纸要求"])
        ingest("Liya Solutions（加拿大）",title,url,section,"详见官网；要求英语口语及书面沟通。"+(" 需要供应商开发及技术图纸阅读能力。" if title=="Solutions Specialist" else ""),tags)
def datwyler():
    url="https://careers.datwyler.com/job/Wuxi-Customer-Service-Representative-JS/1460850733/"
    r=SESSION.get(url,timeout=30);r.raise_for_status()
    soup=BeautifulSoup(r.text,"html.parser")
    t=soup.get_text(" ",strip=True)
    if not all(re.search(re.escape(x),t,re.I) for x in ["Suzhou","Senior Specialist - Customer Service & Inside Sales","Apply now","order fulfilment"]): 
        print("Datwyler listing not verified",flush=True);return
    if not is_open_listing(t):
        print("Datwyler listing explicitly closed; skipped",flush=True);return
    ingest("Datwyler（瑞士）","Senior Specialist - Customer Service & Inside Sales",url,t.split("Senior Specialist - Customer Service & Inside Sales",1)[-1],"详见官网",["欧洲细分行业外企","大型外企","企业官方招聘","多地招聘"],"2026-11-26","苏州 / 无锡 / 上海（官网列示）")
if __name__=="__main__":
    for fn in [speedgoat,liya,discovered_personio]:
        try: fn()
        except Exception as e: print(fn.__name__,str(e),flush=True)
