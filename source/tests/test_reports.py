import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
import importlib.util
import pytest

spec = importlib.util.spec_from_file_location("local_reports", Path(__file__).parents[1] / "backend" / "reports.py")
reports = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reports)

def make_report(**overrides):
    values = dict(submission_id=uuid.uuid4(),source="video",detection_count=3,
        detected_at=datetime.now(timezone.utc),latitude=12.0,longitude=77.0,
        location_source="manual",consent=True)
    values.update(overrides)
    return reports.Report(**values)

def test_save_and_retry(tmp_path):
    path=tmp_path/"private"/"reports.sqlite3"
    report=make_report()
    assert reports.store_report(report,path)==str(report.submission_id)
    reports.store_report(report,path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT detection_count,status FROM reports").fetchall()==[(3,"pending")]

def test_no_fake_device_location(tmp_path):
    with pytest.raises(ValueError):
        reports.store_report(make_report(location_source="device"),tmp_path/"reports.sqlite3")

def test_image_requires_evidence(tmp_path):
    with pytest.raises(ValueError):
        reports.store_report(make_report(source="image"),tmp_path/"reports.sqlite3")

def test_dashboard_filter_counts(tmp_path):
    path=tmp_path/"reports.sqlite3"
    first=make_report()
    second=make_report()
    reports.store_report(first,path)
    reports.store_report(second,path)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE reports SET status='reviewed' WHERE id=?", (str(second.submission_id),))
    data=reports.list_reports(path, "pending")
    assert data["counts"] == {"total":2,"pending":1,"reviewed":1,"repair_reported":0}
    assert [row["id"] for row in data["reports"]] == [str(first.submission_id)]
    assert reports.list_reports(path,"repair_reported")["reports"] == []
