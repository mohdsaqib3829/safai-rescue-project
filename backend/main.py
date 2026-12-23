import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DB_PATH = Path(__file__).resolve().parent / "safai_rescue.db"

app = FastAPI(title="Safai Rescue API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bookings (
                booking_id TEXT PRIMARY KEY,
                user_phone TEXT NOT NULL,
                item_type TEXT NOT NULL,
                weight_kg REAL NOT NULL,
                address TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS complaints (
                complaint_id TEXT PRIMARY KEY,
                user_phone TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                address TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


init_db()


class BookingIn(BaseModel):
    user_phone: str
    item_type: str
    weight_kg: float
    address: str


class ComplaintIn(BaseModel):
    user_phone: str
    category: str
    description: Optional[str] = ""
    address: str


class StatusIn(BaseModel):
    status: str


@app.get("/health")
def health():
    return {"status": "ok"}


RATES_DATA = {
    "Paper": 12,
    "Cardboard": 18,
    "Plastic": 15,
    "Metal": 35,
    "E-Waste": 40,
    "Mixed": 10,
}

@app.get("/rates")
def get_rates():
    return RATES_DATA

@app.put("/rates")
@app.patch("/rates")
@app.post("/rates")
def update_rates(body: dict):
    if "item" in body and "rate" in body:
        RATES_DATA[body["item"]] = body["rate"]
    else:
        for k, v in body.items():
            if isinstance(v, (int, float)):
                RATES_DATA[k] = v
    return {"status": "updated", "rates": RATES_DATA}


@app.post("/bookings")
def create_booking(item: BookingIn):
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM bookings").fetchone()["c"]
        bid = f"SR-{1001 + count}"
        while conn.execute("SELECT 1 FROM bookings WHERE booking_id = ?", (bid,)).fetchone():
            count += 1
            bid = f"SR-{1001 + count}"
        conn.execute(
            """
            INSERT INTO bookings (booking_id, user_phone, item_type, weight_kg, address, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'pending', ?)
            """,
            (bid, item.user_phone.strip(), item.item_type.strip(), float(item.weight_kg), item.address.strip(), now),
        )
        conn.commit()
    return {"booking_id": bid, "status": "pending", "created_at": now}


@app.get("/bookings")
def list_bookings():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT booking_id, user_phone, item_type, weight_kg, address, status, created_at
            FROM bookings
            ORDER BY rowid DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


@app.patch("/bookings/{booking_id}/status")
def update_booking_status(booking_id: str, body: StatusIn):
    status = body.status.strip().lower()
    if status not in ("pending", "done"):
        raise HTTPException(status_code=400, detail="Status must be 'pending' or 'done'")
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE bookings SET status = ? WHERE booking_id = ?",
            (status, booking_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Booking not found")
    return {"booking_id": booking_id, "status": status}


@app.delete("/bookings/{booking_id}")
def delete_booking(booking_id: str):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM bookings WHERE booking_id = ?", (booking_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Booking not found")
    return {"deleted": booking_id}


@app.post("/complaints")
def create_complaint(item: ComplaintIn):
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM complaints").fetchone()["c"]
        cid = f"CMP-{1001 + count}"
        while conn.execute("SELECT 1 FROM complaints WHERE complaint_id = ?", (cid,)).fetchone():
            count += 1
            cid = f"CMP-{1001 + count}"
        conn.execute(
            """
            INSERT INTO complaints (complaint_id, user_phone, category, description, address, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                cid,
                item.user_phone.strip(),
                item.category.strip(),
                (item.description or "").strip(),
                item.address.strip(),
                now,
            ),
        )
        conn.commit()
    return {"complaint_id": cid, "status": "pending", "created_at": now}


@app.get("/complaints")
def list_complaints():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT complaint_id, user_phone, category, description, address, status, created_at
            FROM complaints
            ORDER BY rowid DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


@app.patch("/complaints/{complaint_id}/status")
def update_complaint_status(complaint_id: str, body: StatusIn):
    status = body.status.strip().lower()
    if status not in ("pending", "done"):
        raise HTTPException(status_code=400, detail="Status must be 'pending' or 'done'")
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE complaints SET status = ? WHERE complaint_id = ?",
            (status, complaint_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Complaint not found")
    return {"complaint_id": complaint_id, "status": status}


@app.delete("/complaints/{complaint_id}")
def delete_complaint(complaint_id: str):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM complaints WHERE complaint_id = ?", (complaint_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Complaint not found")
    return {"deleted": complaint_id}
