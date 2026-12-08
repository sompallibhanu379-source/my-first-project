import base64
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from backend import pilot

def test_pilot_sessions_and_origin(monkeypatch):
    monkeypatch.setenv("ROADSIGHT_PILOT","1")
    monkeypatch.setenv("ROADSIGHT_PUBLIC_HOST","roadsight-test.onrender.com")
    monkeypatch.setenv("ROADSIGHT_INVITE_PASSWORD","test-invite-not-a-secret")
    app=FastAPI()
    app.add_middleware(pilot.PilotAccess)
    @app.get("/")
    def home(): return {"ok":True}
    @app.post("/api/detect/test")
    def create(request:Request):
        pilot.register_output(request,"sample")
        return {"ok":True}
    @app.get("/api/output/sample")
    def read(request:Request):
        return {"allowed":pilot.can_read_output(request,"sample")}
    host="https://roadsight-test.onrender.com"
    auth={"Authorization":"Basic "+base64.b64encode(b"roadsight:test-invite-not-a-secret").decode()}
    a=TestClient(app,base_url=host); b=TestClient(app,base_url=host)
    assert a.get("/").status_code==401
    assert a.get("/",headers=auth).status_code==200
    assert b.get("/",headers=auth).status_code==200
    assert a.post("/api/detect/test",headers={**auth,"Origin":"https://example.org"}).status_code==403
    assert a.post("/api/detect/test",headers={**auth,"Origin":host}).status_code==200
    assert a.get("/api/output/sample",headers=auth).json()["allowed"]
    assert not b.get("/api/output/sample",headers=auth).json()["allowed"]

def test_public_access_and_report_proof(monkeypatch):
    from types import SimpleNamespace
    from backend import report_proof
    from fastapi import HTTPException
    import pytest
    monkeypatch.setenv("ROADSIGHT_PILOT","1")
    monkeypatch.setenv("ROADSIGHT_PUBLIC_ACCESS","1")
    monkeypatch.setenv("ROADSIGHT_PUBLIC_HOST","public-test.onrender.com")
    app=FastAPI()
    app.add_middleware(pilot.PilotAccess)
    @app.get("/")
    def home(): return {"ok":True}
    @app.post("/api/detect/test")
    def create(request:Request):
        return {"token":report_proof.issue(request,"image",1,.8,"abc")}
    @app.post("/api/reports")
    def save(request:Request, data:dict):
        token=report_proof.reserve(request,SimpleNamespace(**data))
        report_proof.finish(token)
        return {"ok":True}
    host="https://public-test.onrender.com"
    a=TestClient(app,base_url=host);b=TestClient(app,base_url=host)
    assert a.get("/").status_code==200
    assert b.get("/").status_code==200
    hdr={"Origin":host}
    token=a.post("/api/detect/test",headers=hdr).json()["token"]
    data=dict(report_token=token,source="image",detection_count=1,max_confidence=.8,evidence_jpeg="abc",submission_id="one")
    assert b.post("/api/reports",headers=hdr,json=data).status_code==400
    assert a.post("/api/reports",headers=hdr,json={**data,"evidence_jpeg":"changed"}).status_code==400
    assert a.post("/api/reports",headers=hdr,json=data).status_code==200
    assert a.post("/api/reports",headers=hdr,json={**data,"submission_id":"two"}).status_code==409
