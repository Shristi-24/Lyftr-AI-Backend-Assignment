import sqlite3
from typing import Optional, List, Dict, Any

def insert_message(
    conn: sqlite3.Connection,
    message_id: str,
    from_msisdn: str,
    to_msisdn: str,
    ts: str,
    text: Optional[str],
    created_at: str,
) -> str:
    """
    Returns: "created" or "duplicate"
    """
    try:
        conn.execute(
            """
            INSERT INTO messages (message_id, from_msisdn, to_msisdn, ts, text, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (message_id, from_msisdn, to_msisdn, ts, text, created_at),
        )
        conn.commit()
        return "created"
    except sqlite3.IntegrityError:
        # message_id already exists -> idempotent duplicate
        return "duplicate"

def list_messages(
    conn: sqlite3.Connection,
    limit: int,
    offset: int,
    from_filter: Optional[str],
    since: Optional[str],
    q: Optional[str],
) -> Dict[str, Any]:
    where = []
    params: List[Any] = []

    if from_filter:
        where.append("from_msisdn = ?")
        params.append(from_filter)

    if since:
        where.append("ts >= ?")
        params.append(since)

    if q:
        where.append("LOWER(COALESCE(text,'')) LIKE ?")
        params.append(f"%{q.lower()}%")

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    total = conn.execute(
        f"SELECT COUNT(*) AS c FROM messages {where_sql}",
        params,
    ).fetchone()["c"]

    rows = conn.execute(
        f"""
        SELECT message_id, from_msisdn, to_msisdn, ts, text
        FROM messages
        {where_sql}
        ORDER BY ts ASC, message_id ASC
        LIMIT ? OFFSET ?
        """,
        params + [limit, offset],
    ).fetchall()

    data = [
        {
            "message_id": r["message_id"],
            "from": r["from_msisdn"],
            "to": r["to_msisdn"],
            "ts": r["ts"],
            "text": r["text"],
        }
        for r in rows
    ]

    return {"data": data, "total": total, "limit": limit, "offset": offset}

def compute_stats(conn: sqlite3.Connection) -> Dict[str, Any]:
    total_messages = conn.execute("SELECT COUNT(*) AS c FROM messages").fetchone()["c"]

    senders_count = conn.execute(
        "SELECT COUNT(DISTINCT from_msisdn) AS c FROM messages"
    ).fetchone()["c"]

    top = conn.execute(
        """
        SELECT from_msisdn, COUNT(*) AS c
        FROM messages
        GROUP BY from_msisdn
        ORDER BY c DESC, from_msisdn ASC
        LIMIT 10
        """
    ).fetchall()

    first_last = conn.execute(
        """
        SELECT MIN(ts) AS first_ts, MAX(ts) AS last_ts
        FROM messages
        """
    ).fetchone()

    return {
        "total_messages": total_messages,
        "senders_count": senders_count,
        "messages_per_sender": [{"from": r["from_msisdn"], "count": r["c"]} for r in top],
        "first_message_ts": first_last["first_ts"],
        "last_message_ts": first_last["last_ts"],
    }
