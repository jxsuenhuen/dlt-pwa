"""Archive incompatible recommendations through authenticated job radar API."""
from collect_alfalaval import SESSION,SUPABASE_URL,ANON_KEY,INGEST_SECRET
if __name__=="__main__":
    r=SESSION.post(SUPABASE_URL+"/functions/v1/ingest-job",headers={"apikey":ANON_KEY,"x-job-radar-ingest-secret":INGEST_SECRET},json={"action":"archive_recommendations"},timeout=90)
    r.raise_for_status()
    data=r.json()
    if data.get("success") is not True or not isinstance(data.get("archived"),int):raise RuntimeError("Archive response not verified")
    print("Archived incompatible recommendations:",data["archived"],"scanned:",data["scanned"],flush=True)
