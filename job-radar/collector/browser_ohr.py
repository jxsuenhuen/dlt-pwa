"""Render extra O-HR searches without database credentials. Only IDs and titles cross jobs."""
import json, os, re, subprocess, time
from urllib.parse import quote, urlparse
from urllib.robotparser import RobotFileParser
from urllib.request import Request, urlopen
from role_filter import eligible, DOMAIN, SUPPORT

BASE = "https://www.o-hr.com"
TERMS = ["订单处理", "跟单", "销售支持", "Order Management", "Customer Service"]
EXTRACT = """() => Array.from(document.querySelectorAll('a[href*="/recruit/job/detail/"]'))
.filter(a=>a.getClientRects().length).slice(0,100)
.map(a=>[a.href,a.innerText.trim()])"""

def candidates(rows):
    found = {}
    for href, text in rows:
        p = urlparse(href)
        match = re.fullmatch(r"/recruit/job/detail/([A-Za-z0-9_-]{1,80})", p.path)
        title = " ".join(text.split())
        if not match or p.scheme != "https" or p.netloc not in ("www.o-hr.com","o-hr.com"):
            continue
        if not 2 <= len(title) <= 90 or re.search(r"实习|校招|电话销售|电商客服|业务开发|销售代表|[<>]", title):
            continue
        if (eligible(title) or (DOMAIN.search(title) and SUPPORT.search(title))) and not re.search(r"经理|外贸|主管|总监", title):
            found[match[1]] = title
    return found

def merge(links, raw):
    try:
        extra = json.loads(raw or "{}")
        if not isinstance(extra, dict):
            return links
        rows = [[BASE+"/recruit/job/detail/"+k, v] for k,v in list(extra.items())[:25]
                if isinstance(v,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}",k)]
        return {**links, **{k:v for k,v in candidates(rows).items() if k not in links}}
    except ValueError:
        return links

def cli(*args):
    return subprocess.run(["agent-browser","--session","radar",*args],
        check=True,capture_output=True,text=True,timeout=40).stdout.strip()

def render():
    rules = RobotFileParser()
    from urllib.error import HTTPError
    try:
        with urlopen(Request(BASE+"/robots.txt",headers={"User-Agent":"SuzhouJobRadar/1.0"}),timeout=12) as r:
            rules.parse(r.read().decode("utf8","replace").splitlines())
    except HTTPError as err:
        if err.code != 404: raise
        rules.parse([])
    found = {}
    for term in TERMS:
        url = BASE+"/recruit/job/list?keywords="+quote(term)
        if not all(rules.can_fetch(ua,url) for ua in ("SuzhouJobRadar","*")):
            print("robots disallows search")
            break
        cli("open",url)
        time.sleep(4)
        result = json.loads(cli("--json","eval", """(() => {
            if(location.origin!=='https://www.o-hr.com'||location.pathname!='/recruit/job/list'
              ||/访问过于频繁|安全验证|Too Many Requests|验证码验证/i.test(document.body.innerText))return null;
            return ("""+EXTRACT+""")();
        })()"""))["data"]["result"]
        if result is None:
            print("Stopped at redirect or access challenge")
            break
        found.update(candidates(result))
        print("Rendered",term,"links",len(result),"shortlisted",len(found),flush=True)
    return dict(list(found.items())[:25])

if __name__ == "__main__":
    try:
        jobs = render()
        with open(os.environ["GITHUB_OUTPUT"],"a") as out:
            print("jobs="+json.dumps(jobs,ensure_ascii=True),file=out)
    finally:
        cli("close")
