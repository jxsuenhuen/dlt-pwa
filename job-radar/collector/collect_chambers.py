"""Discover public chamber job-board leads; never publish unverified roles.
Company size, real Suzhou location and application status require verification.
A candidate link is logged, not ingested or pushed."""
import re,time
from urllib.parse import urljoin,urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup

SOURCES=[
 ("中国意大利商会","https://www.cameraitacina.com/job-board/careers-opportunities"),
 ("瑞士商会","https://swisscham.com.cn/jobs"),
 ("英国商会","https://britishchamber.cn/careers/"),
 ("瑞典商会","https://www.swedcham.cn/career"),
 ("中国欧盟商会","https://www.europeanchamber.com.cn/en/job-vacancies"),
]
UA="SuzhouJobRadar"
CITY=re.compile(r"苏州|昆山|太仓|常熟|张家港|\b(suzhou|kunshan|taicang|changshu|zhangjiagang)\b",re.I)
TITLE=re.compile(r"订单|助理|专员|供应链|跟单|SAP|ERP|\b(order|assistant|specialist|coordinator|customer service|sales support|supply chain)\b",re.I)
EXCLUDE=re.compile(r"实习|校招|经理|外贸|财务|成本控制|\b(intern(ship)?|manager|engineer|director|marketing|accounting|technical|finance|business development)\b",re.I)
SESSION=requests.Session()
SESSION.headers["User-Agent"]=UA+"/1.0"
def crawl(name,url):
    parsed=urlparse(url)
    robots=RobotFileParser()
    r=SESSION.get(parsed.scheme+"://"+parsed.netloc+"/robots.txt",timeout=15)
    if r.status_code==404:robots.parse([])
    elif r.ok:robots.parse(r.text.splitlines())
    else:print(name,"robots unavailable",r.status_code);return
    if not robots.can_fetch(UA,url): print(name,"automated access not permitted");return
    response=SESSION.get(url,timeout=25);response.raise_for_status()
    soup=BeautifulSoup(response.text,"html.parser")
    leads={}
    for a in soup.select("a[href]"):
        target=urljoin(url,a["href"])
        if urlparse(target).scheme!="https" or urlparse(target).hostname!=parsed.hostname or target==url:continue
        text=" ".join(a.stripped_strings)
        if not text or len(text)>1800 or not TITLE.search(text) or EXCLUDE.search(text):continue
        if not CITY.search(text):continue
        leads[target]=text[:300]
    print(name,"public leads requiring company and job verification:",len(leads),flush=True)
    for target,title in list(leads.items())[:20]:print("LEAD",name,title,target,flush=True)
if __name__=="__main__":
    for name,url in SOURCES:
        try:crawl(name,url)
        except requests.RequestException as e:print(name,"unavailable",str(e),flush=True)
        except Exception as e:print(name,"scan error",type(e).__name__,flush=True)
        time.sleep(3)
