from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_stats_shape():
    r = client.get("/stats")
    assert r.status_code == 200
    j = r.json()
    assert "total_messages" in j
    assert "senders_count" in j
    assert "messages_per_sender" in j
    assert "first_message_ts" in j
    assert "last_message_ts" in j
