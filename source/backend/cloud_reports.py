"""Optional server-only Supabase staging adapter. No browser keys or public routes."""
import base64
import io
import json
import os
import re
import ssl
import socket
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from urllib.error import HTTPError, URLError
from PIL import Image

class CloudError(RuntimeError):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def cloud_enabled():
    mode = os.getenv("ROADSIGHT_REPORT_STORAGE", "sqlite")
    if mode not in {"sqlite", "supabase"}:
        raise CloudError("Invalid report storage configuration.")
    return mode == "supabase"

def trusted_tls_context():
    # Keep certificate and hostname verification enabled. Python on macOS
    # may lack the system CA bundle; augment it with certifi when available.
    context = ssl.create_default_context()
    try:
        import certifi
    except ImportError:
        return context
    context.load_verify_locations(cafile=certifi.where())
    return context

def call(method, params=None, body=None, prefer=None):
    url = os.getenv("ROADSIGHT_SUPABASE_URL", "").strip().rstrip("/")
    key = os.getenv("ROADSIGHT_SUPABASE_SECRET_KEY", "").strip()
    if not re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", url) or not key.startswith("sb_secret_"):
        raise CloudError("Cloud database credentials are not configured.")
    headers = {"apikey":key, "Accept":"application/json","Content-Type":"application/json","User-Agent":"RoadSight-server/2"}
    if prefer:
        headers["Prefer"] = prefer
    req = Request(url + "/rest/v1/roadsight_reports?" + urlencode(params or {}),
                  data=json.dumps(body,allow_nan=False).encode() if body is not None else None,
                  headers=headers, method=method)
    try:
        with build_opener(NoRedirect(), HTTPSHandler(context=trusted_tls_context())).open(req,timeout=15) as res:
            data = res.read(2_000_001)
            if len(data)>2_000_000:
                raise CloudError("Cloud response exceeded limit.")
            return (json.loads(data) if data else None, res.headers)
    except HTTPError as exc:
        raise CloudError(f"Cloud database rejected the request (HTTP {exc.code}). Check configuration and report limits.") from None
    except URLError as exc:
        reason = exc.reason
        if isinstance(reason, ssl.SSLCertVerificationError):
            message = "Supabase TLS certificate verification failed. Check your Python CA certificates."
        elif isinstance(reason, socket.gaierror):
            message = "Supabase DNS lookup failed. Check internet access and the project URL."
        elif isinstance(reason, TimeoutError):
            message = "Supabase connection timed out. Check internet access."
        else:
            message = "Could not establish an HTTPS connection to Supabase."
        raise CloudError(message) from None
    except ssl.SSLCertVerificationError:
        raise CloudError("Supabase TLS certificate verification failed.") from None
    except TimeoutError:
        raise CloudError("Supabase response timed out.") from None
    except (OSError, ValueError):
        raise CloudError("Supabase response could not be read or decoded.") from None

def compress_evidence(evidence):
    if evidence is None:
        return None
    with Image.open(io.BytesIO(evidence)) as image:
        image = image.convert("RGB")
        for size in (640,480,320):
            image.thumbnail((size,size))
            for quality in (80,65,50):
                out = io.BytesIO()
                image.save(out,format="JPEG",quality=quality)
                if out.tell()<=102400:
                    return base64.b64encode(out.getvalue()).decode("ascii")
    raise ValueError("Evidence could not be compressed under 100 KiB.")

def save_report(report, evidence):
    row=report.model_dump(mode="json",exclude={"submission_id","consent","evidence_jpeg","report_token"})
    row.update(id=str(report.submission_id),evidence_b64=compress_evidence(evidence))
    call("POST",{"on_conflict":"id"},row,"resolution=ignore-duplicates,return=minimal")
    return row["id"]

def list_reports(filter_status):
    counts={}
    for status in ("pending","reviewed","repair_reported"):
        _,headers=call("HEAD",{"select":"id","status":"eq."+status,"limit":"1"},prefer="count=exact")
        try:
            counts[status]=int(headers["Content-Range"].rsplit("/",1)[1])
        except (KeyError, ValueError, AttributeError, IndexError):
            raise CloudError("Cloud report count unavailable.") from None
    counts["total"]=sum(counts.values())
    params={"select":"id,created_at,detected_at,source,detection_count,max_confidence,latitude,longitude,location_source,accuracy_m,location_captured_at,notes,status,has_evidence","order":"created_at.desc","limit":"100"}
    if filter_status!="all":
        params["status"]="eq."+filter_status
    rows,_=call("GET",params)
    return {"counts":counts,"reports":rows}

def evidence(report_id):
    rows,_=call("GET",{"id":"eq."+str(report_id),"select":"evidence_b64","limit":"1"})
    return base64.b64decode(rows[0]["evidence_b64"]) if rows and rows[0]["evidence_b64"] else None

def change_status(report_id,status):
    rows,_=call("PATCH",{"id":"eq."+str(report_id),"select":"id"},{"status":status},"return=representation")
    return bool(rows)

def delete(report_id):
    rows,_=call("DELETE",{"id":"eq."+str(report_id),"select":"id"},prefer="return=representation")
    return bool(rows)
