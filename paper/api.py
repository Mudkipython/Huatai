import json
import secrets
import requests
from paper.practice import active, practice
from paper.scan import fresh, quotes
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
    data = (
        json.loads(path.read_text())["public"]
        if path.exists()
        else {"date": day, "state": "waiting", "pick": None}
    )
    if now.weekday() > 4 or now.strftime("%H:%M") >= "09:50":
        data.update(state="expired", pick=None)
    if data.get("pick"):
        pick = data["pick"]
        code = ("sh" if pick["code"].startswith("6") else "sz") + pick["code"]
        try:
            q = quotes([code]).get(code)
        except requests.RequestException:
            q = None
        now = datetime.now(now.tzinfo)
        if not q or not fresh(q, now) or q["last"] >= q["cap"] or q["at"] < pick["quote"]:
            data.update(state="blocked", pick=None)
        elif now.strftime("%H:%M") >= "09:50":
            data.update(state="expired", pick=None)
        else:
            pick.update(price=q["last"], quote=q["at"])
    data["server"] = now.isoformat()
    return data


app.mount("/", StaticFiles(directory="web", html=True), name="dashboard")
