"""Remove incompatible existing jobs from recommendations, without deleting job IDs or application history."""
import os,re
import requests
from role_filter import eligible,niche_employer

PROJECT="jqyphhdbzrnmjftaqfws"
URL=f"https://api.supabase.com/v1/projects/{PROJECT}/database/query"
HEADERS={"Authorization":"Bearer "+os.environ["SUPABASE_ACCESS_TOKEN"],"Content-Type":"application/json"}
def query(sql):
    r=requests.post(URL,headers=HEADERS,json={"query":sql},timeout=45)
    if not r.ok:
        raise RuntimeError("Recommendation archive SQL request failed: HTTP "+str(r.status_code))
    return r.json()
def main():
    rows=query("select id, company, title, tags, description, requirements from public.job_radar_jobs where status='active' and is_verified=true")
    rejected=[]
    for j in rows:
        tags=j.get("tags") or []
        if "不推荐" in tags:continue
        if not niche_employer(j["company"],tags) or not eligible(j["title"],(j.get("description") or "")+" "+(j.get("requirements") or "")):
            ident=str(j["id"])
            if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",ident):raise ValueError("Invalid job id")
            rejected.append(ident)
    if rejected:
        ids=",".join("'"+i+"'::uuid" for i in rejected)
        result=query("update public.job_radar_jobs set tags=array_append(coalesce(tags,'{}'::text[]),'不推荐'),updated_at=now() where id in ("+ids+") and not ('不推荐'=any(coalesce(tags,'{}'::text[]))) returning id")
        print("Archived incompatible recommendations:",len(result),flush=True)
    else:print("No incompatible recommendations to archive",flush=True)
    print("Job IDs, notification logs and application records retained",flush=True)
if __name__=="__main__":main()
