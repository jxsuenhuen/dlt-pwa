"""Discover active jobs from employer-operated Workday career sites."""
from role_filter import eligible
import hashlib
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from collect_alfalaval import SESSION, SUPABASE_URL, ANON_KEY, INGEST_SECRET

SOURCES = [
 ("博世（Bosch）","bosch.wd3.myworkdayjobs.com","Bosch"),
 ("西门子能源（Siemens Energy）","siemensenergy.wd3.myworkdayjobs.com","External"),
 ("丹佛斯（Danfoss）","danfoss.wd3.myworkdayjobs.com","Danfoss"),
 ("赛默飞（Thermo Fisher）","thermofisher.wd5.myworkdayjobs.com","ThermoFisherCareers"),
 ("艾默生（Emerson）","emerson.wd5.myworkdayjobs.com","External"),
 ("伊顿（Eaton）","eaton.wd1.myworkdayjobs.com","EatonCareers"),
 ("捷普（Jabil）","jabil.wd5.myworkdayjobs.com","Jabil_Careers"),
 ("应用材料（Applied Materials）","amat.wd1.myworkdayjobs.com","External"),
 ("德莎（tesa）","tesa.wd3.myworkdayjobs.com","tesa"),
]
CITY=re.compile(r"suzhou|kunshan|taicang|changshu|zhangjiagang|苏州|昆山|太仓|常熟|张家港",re.I)
MATCH = re.compile(r"order|customer service|customer care|sales support|inside sales|customer operations|SAP|ERP|assistant|specialist|coordinator|订单|跟单|客户服务|销售支持|助理|专员", re.I)
def collect(company,host,site):
    tenant=host.split(".")[0]
    base="https://"+host
    api=base+"/wday/cxs/"+tenant+"/"+site
    seen=set()
    for term in ["Suzhou","Kunshan","苏州","Taicang","Changshu","Zhangjiagang"]:
        for offset in range(0,200,20):
            r=SESSION.post(api+"/jobs",json={"appliedFacets":{},"limit":20,"offset":offset,"searchText":term},timeout=25)
            r.raise_for_status()
            data=r.json()
            postings=data.get("jobPostings",[])
            for j in postings:
                title=j.get("title",""); loc=j.get("locationsText",""); path=j.get("externalPath","")
                if not path.startswith("/job/") or path in seen or not MATCH.search(title) or not CITY.search(loc): continue
                seen.add(path)
                d=SESSION.get(api+path,timeout=25); d.raise_for_status()
                info=d.json().get("jobPostingInfo",{})
                if not info.get("canApply") or not CITY.search(info.get("location",loc)): continue
                url=info.get("externalUrl") or base+"/"+site+path
                if not url.startswith(base+"/"): continue
                desc=BeautifulSoup(info.get("jobDescription",""),"html.parser").get_text(" ",strip=True)
                if not desc or not eligible(title,desc): continue
                date=info.get("startDate","")
                job={"company":company,"title":title,"location":loc,"salary":"","category":"订单管理/处理" if re.search("order|订单|跟单",title,re.I) else "客户服务/销售支持","tags":["企业官方招聘","外企"],"description":desc[:4500],"requirements":"","published_at":date[:10] if re.match(r"^\d{4}-\d{2}-\d{2}",date) else None,"source_url":url,"apply_url":url,"source_name":company+" Workday","status":"active","is_verified":True,"content_hash":hashlib.sha256((host+"|"+path).encode()).hexdigest()}
                result=SESSION.post(SUPABASE_URL+"/functions/v1/ingest-job",headers={"apikey":ANON_KEY,"x-job-radar-ingest-secret":INGEST_SECRET},json=job,timeout=30)
                result.raise_for_status()
                print("Ingested",company,title,flush=True)
            if len(postings)<20: break
    print("Source checked",company,flush=True)
if __name__=="__main__":
    for source in SOURCES:
        try: collect(*source)
        except Exception as e: print("Source unavailable",source[0],str(e),flush=True)
