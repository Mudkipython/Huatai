import json
import secrets
import requests
from paper.practice import active, practice, shortlist

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://huatai-overnight.onrender.com"],
    allow_methods=["GET"],
    allow_headers=["Authorization"],
    allow_private_network=True,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
secret = Path("state/token").read_text().strip()
if len(secret) < 32:
    raise RuntimeError("missing local secret")


@app.middleware("http")
async def secure(req, call_next):
    r = await call_next(req)
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Frame-Options"] = "DENY"
    return r


@app.get("/api/quotes")
def prices(authorization: str = Header(default="")):
    if not secrets.compare_digest(authorization, "Bearer " + secret):
        raise HTTPException(401)
    path = Path("state/prices.json")
    if not path.exists():
        raise HTTPException(503)
    return json.loads(path.read_text())


@app.get("/api/today")
def today(authorization: str = Header(default="")):
    if not secrets.compare_digest(authorization, "Bearer " + secret):
        raise HTTPException(401)
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    if active(now):
        result = practice(now)
        result["server"] = datetime.now(now.tzinfo).isoformat()
        return result
    day = now.date().isoformat()
    path = Path(f"state/{day}.json")
    record = json.loads(path.read_text()) if path.exists() else {}
    data = record.get("public", {"date": day, "state": "waiting", "pick": None})
    if now.weekday() > 4 or now.strftime("%H:%M") >= "09:50":
        data.update(state="expired", pick=None)
    elif data["state"] in ("ready", "blocked"):
        scores = {c: p for c, p in record["ranked"] if p >= 0.50}
        data.update(count=len(scores), pick=None)
        try:
            data = shortlist(data, list(scores), scores)
        except requests.RequestException:
            data.update(state="blocked")
        now = datetime.now(now.tzinfo)
    data["server"] = now.isoformat()
    return data


app.mount("/", StaticFiles(directory="web", html=True), name="dashboard")
