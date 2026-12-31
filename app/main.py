"""The API endpoints (similar to a Spring controller)."""
import os
from dotenv import load_dotenv
load_dotenv()
from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr, Field, HttpUrl
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.auth import current_user, hash_password
from app.checker import check_all, check_monitor, is_safe_url
from app.database import Check, Monitor, Session, User

CHECK_SECONDS = max(30, int(os.getenv("CHECK_SECONDS", "60")))
MAX_MONITORS = 10
PAGE = Path(__file__).parent.parent / "static" / "index.html"


@asynccontextmanager
async def lifespan(app):
    scheduler = BackgroundScheduler()
    scheduler.add_job(check_all, "interval", seconds=CHECK_SECONDS)
    scheduler.start()  # runs when the server starts
    yield
    scheduler.shutdown()  # runs when the server stops


app = FastAPI(title="APIWatch", lifespan=lifespan)


# Request bodies (like DTOs in Java)
class Signup(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=100)


class NewMonitor(BaseModel):
    url: HttpUrl


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(PAGE)


@app.post("/signup", status_code=201)
def signup(data: Signup):
    with Session() as db:
        db.add(User(email=data.email.lower(), password_hash=hash_password(data.password)))
        try:
            db.commit()
        except IntegrityError:
            raise HTTPException(409, "Email already registered")
    return {"message": "Account created"}


def find_monitor(db, monitor_id, user):
    """Users can only reach their own monitors."""
    monitor = db.get(Monitor, monitor_id)
    if monitor is None or monitor.user_id != user.id:
        raise HTTPException(404, "Monitor not found")
    return monitor


@app.post("/monitors", status_code=201)
def add_monitor(data: NewMonitor, user: User = Depends(current_user)):
    url = str(data.url)
    if not is_safe_url(url):
        raise HTTPException(400, "This address is private or cannot be found")
    with Session() as db:
        count = db.scalar(select(func.count()).select_from(Monitor).where(Monitor.user_id == user.id))
        if count >= MAX_MONITORS:
            raise HTTPException(400, f"Limit of {MAX_MONITORS} monitors reached")
        monitor = Monitor(user_id=user.id, url=url)
        db.add(monitor)
        db.commit()
        return {"id": monitor.id, "url": url}


@app.get("/monitors")
def get_monitors(user: User = Depends(current_user)):
    result = []
    with Session() as db:
        for monitor in db.scalars(select(Monitor).where(Monitor.user_id == user.id)):
            checks = select(Check).where(Check.monitor_id == monitor.id)
            total = db.scalar(select(func.count()).select_from(checks.subquery()))
            up = db.scalar(select(func.count()).select_from(checks.where(Check.is_up).subquery()))
            last = db.scalar(checks.order_by(Check.id.desc()).limit(1))
            result.append({
                "id": monitor.id,
                "url": monitor.url,
                "is_up": last.is_up if last else None,
                "response_ms": last.response_ms if last else None,
                "uptime_percent": round(up * 100 / total, 1) if total else None,
            })
    return result


@app.post("/monitors/{monitor_id}/check")
def check_now(monitor_id: int, user: User = Depends(current_user)):
    with Session() as db:
        find_monitor(db, monitor_id, user)
    return check_monitor(monitor_id)


@app.get("/monitors/{monitor_id}/history")
def history(monitor_id: int, failures_only: bool = False, user: User = Depends(current_user)):
    with Session() as db:
        find_monitor(db, monitor_id, user)
        query = select(Check).where(Check.monitor_id == monitor_id)
        if failures_only:
            query = query.where(Check.is_up == False)  # noqa: E712
        return [
            {"checked_at": c.checked_at, "status_code": c.status_code,
             "response_ms": c.response_ms, "is_up": c.is_up}
            for c in db.scalars(query.order_by(Check.id.desc()).limit(20))
        ]


@app.delete("/monitors/{monitor_id}")
def delete_monitor(monitor_id: int, user: User = Depends(current_user)):
    with Session() as db:
        monitor = find_monitor(db, monitor_id, user)
        db.execute(delete(Check).where(Check.monitor_id == monitor_id))
        db.delete(monitor)
        db.commit()
    return {"deleted": monitor_id}
