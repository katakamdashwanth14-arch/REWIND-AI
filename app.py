import os, json, sqlite3, urllib.request
from contextlib import closing
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from typing import Literal

root = Path(__file__).parent
app = FastAPI(title="Rewind AI")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1","localhost"])
key = os.getenv("HINDSIGHT_API_KEY")
base = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io" if key else "").rstrip("/")
mode = "Hindsight" if base else "Local SQLite"

class Case(BaseModel):
    service: Literal["Checkout","Billing","Inventory"]
    fault: Literal["Leak","Burst"]
    minute: int = Field(ge=0, le=59)
    rate: int = Field(ge=1, le=5)

def simulate(c, action, demand_delta=0):
    lost = 0
    counts = []
    for t in range(60):
        active = t >= c.minute
        leaked = 0
        if c.fault=="Leak":
            leaked = min(100,min(t,c.minute)*c.rate) + max(0,t-c.minute)*c.rate
        if active and action=="repair":
            leaked = 0
        pool = 150 if active and action=="expand" else 100
        demand = (135 if c.fault=="Burst" and 10<=t<45 else 75) + demand_delta
        missed = max(0,demand-max(0,pool-leaked))
        lost += missed*60
        counts.append(missed)
    return dict(total=lost, series=counts)

@app.post("/replay")
def replay(c: Case):
    runs = {a:simulate(c,a) for a in ("baseline","expand","repair")}
    wins = [simulate(c,"expand",d)["total"]-simulate(c,"repair",d)["total"] for d in range(-20,21)]
    return dict(runs=runs, repair=sum(x>0 for x in wins), expand=sum(x<0 for x in wins), mode=mode)

def remote(suffix, data):
    headers = {"Content-Type":"application/json"}
    if key:
        headers["Authorization"]="Bearer "+key
    req = urllib.request.Request(base+"/v1/default/banks/rewind-lab/memories"+suffix,
                                 json.dumps(data).encode(), headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.load(res)
    except (OSError,ValueError):
        raise HTTPException(502,"Hindsight request failed. Check endpoint, bank and credentials.")

@app.post("/memory/{operation}")
def memory(operation: Literal["retain","recall"], c:Case, request:Request):
    if request.headers.get("x-rewind")!="1":
        raise HTTPException(403)
    symptom = "steady traffic with rising borrowed connections" if c.fault=="Leak" else "traffic surge with stable connection returns"
    query = "Pool saturation with "+symptom
    runs = replay(c)["runs"]
    note = f"Synthetic {c.service} incident. {query}. Leak rate {c.rate if c.fault=='Leak' else 0}/min. Intervention at minute {c.minute}. Rejected requests over one hour: " + ", ".join(f"{a} {v['total']}" for a,v in runs.items())
    if base:
        if operation=="retain":
            result=remote("",{"items":[{"content":note}]})
            if result.get("success") is False:
                raise HTTPException(502,"Retention unsuccessful")
            return ["Hindsight accepted the case. Recall may take a moment."]
        return [item["text"] for item in remote("/recall",{"query":query})["results"][:4]]
    with closing(sqlite3.connect(root/"cases.db")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS cases(symptom TEXT,note TEXT UNIQUE)")
        if operation=="retain":
            db.execute("INSERT OR IGNORE INTO cases VALUES(?,?)",(symptom,note))
            return ["Case saved locally. Switch services and recall to compare."]
        return [r[0] for r in db.execute("SELECT note FROM cases WHERE symptom=? ORDER BY rowid DESC LIMIT 4",(symptom,))]

@app.get("/")
def home():
    return FileResponse(root/"index.html")
