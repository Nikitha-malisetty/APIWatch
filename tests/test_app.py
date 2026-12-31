import uuid

from fastapi.testclient import TestClient

from app import checker
from app.main import app

client = TestClient(app)
URL = "http://8.8.8.8/"  # a public IP address, so no DNS lookup is needed


def new_user():
    email = f"{uuid.uuid4().hex}@example.com"
    client.post("/signup", json={"email": email, "password": "password123"})
    return (email, "password123")


def add(user):
    return client.post("/monitors", json={"url": URL}, auth=user).json()["id"]


def test_wrong_password():
    email, _ = new_user()
    assert client.get("/monitors", auth=(email, "wrong-password")).status_code == 401


def test_duplicate_signup():
    email, password = new_user()
    again = client.post("/signup", json={"email": email, "password": password})
    assert again.status_code == 409


def test_private_addresses_are_blocked():
    user = new_user()
    for url in ["http://127.0.0.1/", "http://192.168.1.1/", "http://localhost/"]:
        response = client.post("/monitors", json={"url": url}, auth=user)
        assert response.status_code == 400


def test_users_cannot_touch_others_monitors():
    monitor_id = add(new_user())
    response = client.delete(f"/monitors/{monitor_id}", auth=new_user())
    assert response.status_code == 404


def test_alerts_uptime_and_history(monkeypatch):
    alerts = []
    monkeypatch.setattr(checker, "send_alert", lambda to, subject: alerts.append(subject))
    user = new_user()
    monitor_id = add(user)

    # Pretend the site is down 4 times, then up (no real internet needed)
    for status in [500, 500, 500, 500, 200]:
        monkeypatch.setattr(checker, "ping", lambda url: (status, 10))
        client.post(f"/monitors/{monitor_id}/check", auth=user)

    assert alerts == [f"DOWN: {URL}", f"RECOVERED: {URL}"]
    assert client.get("/monitors", auth=user).json()[0]["uptime_percent"] == 20.0
    failures = client.get(f"/monitors/{monitor_id}/history?failures_only=true", auth=user)
    assert len(failures.json()) == 4

    assert client.delete(f"/monitors/{monitor_id}", auth=user).status_code == 200


def test_dashboard_loads():
    assert "APIWatch" in client.get("/").text
