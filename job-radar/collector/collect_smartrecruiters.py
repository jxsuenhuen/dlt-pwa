"""Employer-published SmartRecruiters postings."""
from role_filter import eligible
import re, hashlib
from bs4 import BeautifulSoup
from collect_alfalaval import SESSION,SUPABASE_URL,ANON_KEY,INGEST_SECRET
from collect_workday import CITY,MATCH
BASE="https://api.smartrecruiters.com/v1/companies/"
def run(company,slug):
    offset=0
    while offset<2000:
        r=SESSION.get(BASE+slug+"/postings",params={"country":"cn","limit":100,"offset":offset},timeout=30)
        r.raise_for_status()
        rows=r.json().get("content",[])
        for j in rows:
            loc=j.get("location",{})
            city=loc.get("city","") or ""
            title=j.get("name","")
            if not CITY.search(city) or not MATCH.search(title): continue
            ident=j["id"]
            d=SESSION.get(BASE+slug+"/postings/"+ident,timeout=30)
            d.raise_for_status()
            detail=d.json()
            url=detail.get("postingUrl") or j.get("postingUrl") or "https://jobs.smartrecruiters.com/"+slug+"/"+ident
            apply=detail.get("applyUrl")
            if not apply or not apply.startswith("https://"): continue
            sections=detail.get("jobAd",{}).get("sections",{})
            def clean(key):
                return BeautifulSoup(sections.get(key,{}).get("text",""),"html.parser").get_text(" ",strip=True)[:4500]
            desc=clean("jobDescription")
            if not desc or not eligible(title,desc+clean('qualifications')): continue
            job=dict(company=company,title=title,location=city,salary="",category="订单管理/处理" if re.search("order|订单|跟单",title,re.I) else "客户服务/销售支持",tags=["外企","企业官方招聘"],description=desc,requirements=clean("qualifications"),published_at=(j.get("releasedDate") or "")[:10] or None,source_url=url,apply_url=apply,source_name=company+" SmartRecruiters",status="active",is_verified=True,content_hash=hashlib.sha256((slug+"|"+ident).encode()).hexdigest())
            result=SESSION.post(SUPABASE_URL+"/functions/v1/ingest-job",headers={"apikey":ANON_KEY,"x-job-radar-ingest-secret":INGEST_SECRET},json=job,timeout=30)
            result.raise_for_status()
            print("Ingested",company,title,flush=True)
        if len(rows)<100: break
        offset+=100
if __name__=="__main__":
    run("博世（Bosch）","BoschGroup")
