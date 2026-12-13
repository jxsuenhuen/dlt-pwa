"""Read public ATS feeds for employers already in the Suzhou watchlist.
Only reviewed, niche employers may be ingested; other results are reviewable leads.
No private APIs, login, or application submission.
"""
import hashlib,json,re,time,html
from pathlib import Path
from urllib.parse import urlparse,urljoin
from xml.etree import ElementTree as ET
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
import requests
SESSION=requests.Session()
SESSION.headers['User-Agent']='SuzhouJobRadar/1.0'
from role_filter import eligible,niche_employer

CITY=re.compile(r"\b(suzhou|kunshan|taicang|changshu|zhangjiagang)\b|苏州|昆山|太仓|常熟|张家港",re.I)
TOKEN=re.compile(r"^[a-zA-Z0-9_-]+$")
def plain(s):return BeautifulSoup(html.unescape(str(s or "")),"html.parser").get_text(" ",strip=True)
def iso(s):
    s=str(s or "")[:10]
    return s if re.fullmatch(r"\d{4}-\d{2}-\d{2}",s) else None
def provider(url):
    u=urlparse(url); host=u.hostname or ""; parts=u.path.strip("/").split("/")
    if host in ("boards.greenhouse.io","job-boards.greenhouse.io") and parts and TOKEN.fullmatch(parts[0]):return ("greenhouse",parts[0],"")
    if host in ("jobs.lever.co","jobs.eu.lever.co") and parts and TOKEN.fullmatch(parts[0]):return ("lever",parts[0],"eu" if host=="jobs.eu.lever.co" else "")
    if re.fullmatch(r"[a-z0-9-]+\.jobs\.personio\.(com|de)",host):return ("personio",host,"")
    return None
def get(url,**kw):
    r=SESSION.get(url,timeout=30,**kw)
    r.raise_for_status()
    return r
def row(ident,title,location,desc,url,apply=None,date=None):
    return dict(ident=str(ident or ""),title=str(title or ""),location=str(location or ""),desc=plain(desc),url=url or "",apply=apply or url or "",date=iso(date))
def fetch(board):
    system,token,region=board
    if system=="greenhouse":
        data=get("https://boards-api.greenhouse.io/v1/boards/"+token+"/jobs",params={"content":"true"}).json()
        if not isinstance(data.get("jobs"),list):raise ValueError("invalid Greenhouse feed")
        for j in data["jobs"]:
            yield row(j.get("id"),j.get("title"),(j.get("location") or {}).get("name"),j.get("content"),j.get("absolute_url"))
    elif system=="lever":
        base="https://api.eu.lever.co/v0/postings/" if region=="eu" else "https://api.lever.co/v0/postings/"
        for offset in range(0,2000,100):
            data=get(base+token,params={"mode":"json","limit":100,"skip":offset}).json()
            if not isinstance(data,list):raise ValueError("invalid Lever feed")
            for j in data:
                c=j.get("categories") or {}
                loc=c.get("location") or ""
                if c.get("allLocations"):loc+=" / "+" / ".join(c["allLocations"])
                yield row(j.get("id"),j.get("text"),loc,j.get("descriptionPlain") or j.get("description"),j.get("hostedUrl"),j.get("applyUrl"))
            if len(data)<100:break
            time.sleep(2)
    elif system=="personio":
        root=ET.fromstring(get("https://"+token+"/xml",params={"language":"en"}).content)
        for j in root.findall(".//position"):
            ident=j.findtext("id","")
            if not ident.isdigit():continue
            desc=" ".join(x.text or "" for x in j.findall(".//jobDescription/value"))
            loc=" / ".join(x.text or "" for x in j.findall("./office")+j.findall("./additionalOffices/office"))
            yield row(ident,j.findtext("name",""),loc,desc,"https://"+token+"/job/"+ident,date=j.findtext("createdAt"))
def boards(e):
    url=e["careers"]
    direct=provider(url)
    if direct:return [direct]
    p=urlparse(url)
    robots=RobotFileParser()
    r=SESSION.get(p.scheme+"://"+p.netloc+"/robots.txt",timeout=15)
    if r.status_code==404:robots.parse([])
    elif r.ok:robots.parse(r.text.splitlines())
    else:return []
    if not robots.can_fetch("SuzhouJobRadar",url):return []
    r=get(url)
    direct=provider(r.url)
    found={direct} if direct else set()
    soup=BeautifulSoup(r.text,"html.parser")
    for a in soup.select("a[href],iframe[src]"):
        b=provider(urljoin(r.url,a.get("href") or a.get("src")))
        if b:found.add(b)
    return sorted(found)[:3]
def process(e,b):
    seen=matched=0
    for j in fetch(b):
        seen+=1
        if not j["ident"] or not CITY.search(j["location"]) or not eligible(j["title"],j["desc"]):continue
        if any(urlparse(j[k]).scheme!="https" or not urlparse(j[k]).hostname for k in ("url","apply")):continue
        matched+=1
        # Use established dedicated collectors for existing employers; do not duplicate their records.
        # Unreviewed employer size or ownership must never trigger a notification.
        print("ATS_LEAD",e["name"],b[0],j["title"],j["location"],j["url"],flush=True)
    print("ATS_SCAN",e["name"],b[0],"published",seen,"matching leads",matched,flush=True)
def tests():
    assert provider("https://job-boards.greenhouse.io/acme/jobs/123")==("greenhouse","acme","")
    assert provider("https://jobs.eu.lever.co/acme/123")==("lever","acme","eu")
    assert provider("https://speedgoat.jobs.personio.com/job/2670489")==("personio","speedgoat.jobs.personio.com","")
    assert provider("https://example.com/jobs/lever")==None
    assert not CITY.search("Shanghai, China")
    assert CITY.search("Suzhou, China")
if __name__=="__main__":
    tests()
    entries=json.loads((Path(__file__).resolve().parents[1]/"employers.json").read_text(encoding="utf-8"))
    for e in entries:
        try:
            bs=boards(e)
            if not bs:print("ATS_SCAN",e["name"],"no supported public board identified",flush=True)
            for b in bs:process(e,b);time.sleep(3)
        except Exception as exc:print("ATS_SCAN",e["name"],"unavailable",type(exc).__name__,str(exc)[:220],flush=True)
        time.sleep(3)
