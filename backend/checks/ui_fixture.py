"""Private test transport for the Playwright suite. No socket or HTTP server."""
import contextlib
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from threading import Lock

from fastapi import FastAPI
from fastapi.testclient import TestClient
import database
import csr
import company_api as companies
from auth import get_current_user

def fixture():
    database.init_db()
    companies.init_companies()
    csr.init_desk()
    app = FastAPI()
    for router in (csr.portal, csr.router, companies.router):
        app.include_router(router)
    identity = {"user_id": "owner"}
    app.dependency_overrides[get_current_user] = lambda: identity
    company = companies.new_company(companies.CompanyCreate(name="Demo · Northline"), identity)["id"]
    companies.new_company(companies.CompanyCreate(name="Demo · Studio"), identity)
    api = TestClient(app)
    path = "/companies/"+company
    api.put(path+"/desk/activate").raise_for_status()
    api.post(path+"/knowledge",json={"title":"Returns and exchanges","raw_text":"Returns are accepted within 14 days with proof of purchase."}).raise_for_status()
    for i in range(4):
        identity["user_id"] = "test"+str(i)
        api.post("/support/account",json={"role":"customer"}).raise_for_status()
        api.put("/support/destination/"+company).raise_for_status()
        code = api.get("/support").json()["code"]
        ref = str(1100+i)
        csr.save_record(csr.Record(ref=ref,status="Dispatched",detail="Expected tomorrow.",customer=code),company)
        def send(q,call=None):
            response=api.post("/support/turn",json={"company":company,"query":q,"call_id":call})
            response.raise_for_status()
            return response.json()["call_id"]
        send("Track order "+ref)
        if i==1:
            send("Order 777")
        if i==2:
            call=send("File a complaint")
            send("My package arrived damaged.",call)
            send("Yes",call)
    for line in sys.stdin:
        args=json.loads(line)
        identity["user_id"]=args["user"]
        r=api.request(args["method"],args["path"],json=args["body"])
        print(json.dumps({"status":r.status_code,"body":r.json()}),file=sys.__stdout__,flush=True)
    api.close()

if __name__=="__main__":
    runtime=SimpleNamespace(processing_lock=Lock(),sync_tenant_vectors=lambda *_: None,
        tokenizer=SimpleNamespace(encode=lambda s,**kw:list(s),decode=lambda a,**kw:"".join(a)))
    with tempfile.TemporaryDirectory() as folder, patch.object(database,"DB_PATH",Path(folder)/"test.db"), \
         patch.dict(sys.modules,{"processing_api":runtime}), patch("company_selector.predict",return_value="ORDER"), \
         patch("company_api.retrieve_company",return_value={"decision":"no_matches","passages":[],"total_latency_seconds":0}), \
         contextlib.redirect_stdout(sys.stderr):
        fixture()
