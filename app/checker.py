"""Checks URLs, saves results and decides when to alert."""
import ipaddress
import socket
import time
from datetime import timedelta
from urllib.parse import urlsplit

import httpx
from sqlalchemy import delete, select

from app.alerts import send_alert
from app.database import Check, Monitor, Session, User, now

FAILURES_BEFORE_ALERT = 3


def is_safe_url(url):
    """Block private and local addresses (protection against SSRF)."""
    try:
        host = urlsplit(url).hostname
        addresses = socket.getaddrinfo(host, None)
        return all(ipaddress.ip_address(a[4][0]).is_global for a in addresses)
    except (OSError, ValueError):
        return False


def ping(url):
    """Returns (status_code, response_ms). status_code is None if there's no reply."""
    start = time.perf_counter()
    status = None
    if is_safe_url(url):
        try:
            # stream: read the status without downloading the whole page
            with httpx.stream("GET", url, timeout=10) as response:
                status = response.status_code
        except httpx.HTTPError:
            pass
    return status, round((time.perf_counter() - start) * 1000)


def check_monitor(monitor_id):
    with Session() as db:
        monitor = db.get(Monitor, monitor_id)
        if monitor is None:
            return None

        status, ms = ping(monitor.url)
        is_up = status is not None and status < 400
        db.add(Check(monitor_id=monitor.id, status_code=status, response_ms=ms, is_up=is_up))

        message = None
        if is_up:
            if monitor.alerted:
                message = f"RECOVERED: {monitor.url}"
            monitor.fail_count = 0
            monitor.alerted = False
        else:
            monitor.fail_count += 1
            if monitor.fail_count >= FAILURES_BEFORE_ALERT and not monitor.alerted:
                message = f"DOWN: {monitor.url}"
                monitor.alerted = True

        email = db.get(User, monitor.user_id).email
        db.commit()

    if message:
        send_alert(email, message)
    return {"status_code": status, "response_ms": ms, "is_up": is_up}


def check_all():
    """The background job: check every monitor and delete old history."""
    with Session() as db:
        db.execute(delete(Check).where(Check.checked_at < now() - timedelta(days=7)))
        db.commit()
        ids = db.scalars(select(Monitor.id)).all()

    for monitor_id in ids:
        try:
            check_monitor(monitor_id)
        except Exception as error:  # one bad monitor must not stop the others
            print(f"Check failed for monitor {monitor_id}: {error}")
