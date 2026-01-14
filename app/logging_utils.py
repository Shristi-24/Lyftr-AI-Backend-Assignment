import json
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def log_json(payload: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()

class RequestLogContext:
    def __init__(self, request_id: str):
        self.request_id = request_id
        self.start = time.perf_counter()

    def finish(
        self,
        method: str,
        path: str,
        status: int,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        latency_ms = round((time.perf_counter() - self.start) * 1000, 2)
        payload = {
            "ts": now_iso(),
            "level": "INFO",
            "request_id": self.request_id,
            "method": method,
            "path": path,
            "status": status,
            "latency_ms": latency_ms,
        }
        if extra:
            payload.update(extra)
        log_json(payload)

def new_request_id() -> str:
    return str(uuid.uuid4())
