"""Monitor employer career pages for reviewable leads, not verified vacancies."""
import json,re,time
from pathlib import Path
from urllib.parse import urljoin,urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from role_filter import eligible
UA="SuzhouJobRadar"
S=requests.Session()
S.headers["User-Agent"]=UA+"/1.0"
CITY=re.compile(r"\b(suzhou|kunshan|taicang|changshu|zhangjiagang)\b|苏州|昆山|太仓|常熟|张家港",re.I)
def scan(e):
    url=e["careers"]; p=urlparse(url)
    robots=RobotFileParser()
    r=S.get(p.scheme+"://"+p.netloc+"/robots.txt",timeout=15)
    if r.status_code==404:robots.parse([])
    elif r.ok:robots.parse(r.text.splitlines())
    else: print("EMPLOYER",e["name"],"robots unavailable",r.status_code);return
    if not robots.can_fetch(UA,url):print("EMPLOYER",e["name"],"automated access not permitted");return
    r=S.get(url,timeout=25);r.raise_for_status()
    soup=BeautifulSoup(r.text,"html.parser")
    leads={}
    for a in soup.select("a[href]"):
        href=urljoin(r.url,a["href"]); target=urlparse(href)
        if target.scheme!="https" or target.hostname!=urlparse(r.url).hostname or href==r.url:continue
        title=" ".join(a.stripped_strings).strip()
        if not title or len(title)>180:continue
        parent=a.parent
        context=" ".join(parent.stripped_strings)[:800] if parent else title
        if not CITY.search(context) or not eligible(title,context):continue
        leads[href]=title
    print("EMPLOYER",e["name"],"candidate links",len(leads),flush=True)
    for href,title in list(leads.items())[:20]:print("EMPLOYER_LEAD",e["name"],title,href,flush=True)
if __name__=="__main__":
    entries=json.loads((Path(__file__).resolve().parents[1]/"employers.json").read_text(encoding="utf-8"))
    for e in entries:
        if e.get("career_status")=="not_identified":
            print("CAREER_PAGE_PENDING",e["name"],flush=True)
            continue
        if e["kind"]=="known":continue
        try:scan(e)
        except requests.RequestException as exc:print("EMPLOYER",e["name"],"unavailable",str(exc),flush=True)
        except Exception as exc:print("EMPLOYER",e["name"],"error",type(exc).__name__,flush=True)
        time.sleep(3)
