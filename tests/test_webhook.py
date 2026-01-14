import hmac, hashlib
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def sig(secret: str, body: str) -> str:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()

def test_invalid_signature_401(monkeypatch):
    # In compose eval, env is set. For local tests, ensure secret exists.
    body = '{"message_id":"m1","from":"+919876543210","to":"+14155550100","ts":"2025-01-15T10:00:00Z","text":"Hello"}'
    r = client.post("/webhook", data=body, headers={"Content-Type":"application/json","X-Signature":"123"})
    assert r.status_code == 401
    assert r.json()["detail"] == "invalid signature"
