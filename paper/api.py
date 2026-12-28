import json
import secrets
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
    if req.headers.get("origin") == "https://huatai-overnight.onrender.com":
        r.headers["Access-Control-Allow-Private-Network"] = "true"
    return r


@app.get("/api/today")
def today(authorization: str = Header(default="")):
    if not secrets.compare_digest(authorization, "Bearer " + secret):
        raise HTTPException(401)
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    day = now.date().isoformat()
    path = Path(f"state/{day}.json")
    data = (
        json.loads(path.read_text())["public"]
        if path.exists()
        else {"date": day, "state": "waiting", "pick": None}
    )
    if now.weekday() > 4 or now.strftime("%H:%M") >= "09:50":
        data.update(state="expired", pick=None)
    if data.get("pick"):
        quote = datetime.strptime(data["pick"]["quote"], "%Y%m%d%H%M%S").replace(
            tzinfo=now.tzinfo
        )
        if (now - quote).total_seconds() > 120:
            data.update(state="expired", pick=None)
    data["server"] = now.isoformat()
    return data


app.mount("/", StaticFiles(directory="web", html=True), name="dashboard")
