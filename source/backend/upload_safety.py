"""Local staging upload limits; not a substitute for production access controls."""
import asyncio
import time
from pathlib import Path
from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError
from starlette.responses import JSONResponse
import io

def check_image(content, max_pixels):
    try:
        with Image.open(io.BytesIO(content)) as img:
            if img.width*img.height > max_pixels:
                raise HTTPException(413,"Image dimensions exceed the allowed limit.")
            img.verify()
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        raise HTTPException(400,"Invalid or unsupported image.") from None

def prune_outputs(directory: Path, now=None):
    now=time.time() if now is None else now
    for p in directory.iterdir():
        if p.suffix.lower() not in {".jpg",".mp4"} or not p.is_file():
            continue
        try:
            if now-p.stat().st_mtime > 3600:
                p.unlink(missing_ok=True)
        except OSError:
            pass

class UploadSafety:
    def __init__(self, app, max_bytes):
        self.app=app
        self.max_bytes=max_bytes
        self.slots=asyncio.Semaphore(2)

    async def __call__(self, scope, receive, send):
        if scope["type"]!="http":
            return await self.app(scope,receive,send)
        path=scope.get("path","")
        if not path.startswith("/api/detect/"):
            return await self.app(scope,receive,send)
        limit=min(self.max_bytes,2*1024*1024) if path.endswith("/frame") else self.max_bytes
        headers=dict(scope.get("headers",[]))
        try:
            length=int(headers.get(b"content-length",b"0"))
        except ValueError:
            return await JSONResponse({"detail":"Invalid content length."},status_code=400)(scope,receive,send)
        if length<0 or length>limit:
            return await JSONResponse({"detail":"Upload too large."},status_code=413)(scope,receive,send)
        if self.slots.locked():
            return await JSONResponse({"detail":"Detection server busy. Retry shortly."},status_code=429)(scope,receive,send)
        async with self.slots:
            total=0
            async def bounded_receive():
                nonlocal total
                msg=await receive()
                if msg["type"]=="http.request":
                    total+=len(msg.get("body",b""))
                    if total>limit:
                        raise HTTPException(413,"Upload too large.")
                return msg
            await self.app(scope,bounded_receive,send)
