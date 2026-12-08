from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import admin
from backend.reports import router

def test_dashboard_auth(monkeypatch):
    monkeypatch.setenv("ROADSIGHT_ADMIN_PASSWORD","test-only-password-123")
    monkeypatch.setenv("ROADSIGHT_LOCAL_REPORTS","1")
    monkeypatch.setenv("ROADSIGHT_REPORT_STORAGE","sqlite")
    app=FastAPI()
    app.include_router(admin.router)
    app.include_router(router)
    client=TestClient(app,base_url="http://127.0.0.1:8000",client=("127.0.0.1",50000))
    headers={"X-RoadSight-Local":"1","Origin":"http://127.0.0.1:8000"}
    assert client.get("/api/reports",headers=headers).status_code==401
    assert client.post("/api/admin/login",headers=headers,json={"password":"incorrect"}).status_code==401
    assert client.post("/api/admin/login",headers=headers,json={"password":"test-only-password-123"}).status_code==200
    # Test authorization without reading real reports.
    assert client.get("/api/reports/00000000-0000-4000-8000-000000000000/evidence",headers=headers).status_code==404
    assert client.post("/api/admin/logout",headers=headers).status_code==200
    assert client.get("/api/reports",headers=headers).status_code==401
