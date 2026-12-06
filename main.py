import os
import sqlite3
from contextlib import contextmanager, asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

DB_PATH = os.getenv("DB_PATH", "helpdesk.db")

PLANS = {
    "Basic": 3,
    "Premium": 10
}

security = HTTPBearer()


@contextmanager
def database():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with database() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tenants (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                api_token TEXT NOT NULL UNIQUE,
                plan TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open',
                created_at TEXT NOT NULL,
                FOREIGN KEY (tenant_id) REFERENCES tenants(id)
            );
        """)

        conn.executemany("""
            INSERT OR IGNORE INTO tenants
            (id, name, api_token, plan)
            VALUES (?, ?, ?, ?)
        """, [
            (1, "Organisation A", "token-a", "Basic"),
            (2, "Organisation B", "token-b", "Premium")
        ])


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(
    title="Help Desk SaaS",
    description="Multi-tenant technical support service",
    version="1.0.0",
    lifespan=lifespan
)


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)


def get_tenant(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    with database() as conn:
        tenant = conn.execute(
            "SELECT * FROM tenants WHERE api_token = ?",
            (credentials.credentials,)
        ).fetchone()

        if tenant is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid API token"
            )

        return dict(tenant)


@app.get("/")
def root():
    return {
        "service": "Help Desk SaaS",
        "status": "running",
        "documentation": "/docs"
    }


@app.get("/tenant")
def tenant_info(tenant=Depends(get_tenant)):
    with database() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE tenant_id = ?",
            (tenant["id"],)
        ).fetchone()[0]

    limit = PLANS[tenant["plan"]]

    return {
        "tenant_id": tenant["id"],
        "name": tenant["name"],
        "plan": tenant["plan"],
        "ticket_limit": limit,
        "used": count,
        "remaining": limit - count
    }


@app.post("/tickets", status_code=201)
def create_ticket(ticket: TicketCreate, tenant=Depends(get_tenant)):
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")

        count = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE tenant_id = ?",
            (tenant["id"],)
        ).fetchone()[0]

        if count >= PLANS[tenant["plan"]]:
            raise HTTPException(
                status_code=403,
                detail="Ticket limit reached"
            )

        cursor = conn.execute("""
            INSERT INTO tickets
            (tenant_id, title, description, status, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            tenant["id"],
            ticket.title,
            ticket.description,
            "Open",
            datetime.now(timezone.utc).isoformat()
        ))

        result = conn.execute(
            "SELECT * FROM tickets WHERE id = ? AND tenant_id = ?",
            (cursor.lastrowid, tenant["id"])
        ).fetchone()

        return dict(result)


@app.get("/tickets")
def list_tickets(tenant=Depends(get_tenant)):
    with database() as conn:
        tickets = conn.execute(
            "SELECT * FROM tickets WHERE tenant_id = ? ORDER BY id",
            (tenant["id"],)
        ).fetchall()

        return [dict(ticket) for ticket in tickets]


@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int, tenant=Depends(get_tenant)):
    with database() as conn:
        ticket = conn.execute(
            "SELECT * FROM tickets WHERE id = ? AND tenant_id = ?",
            (ticket_id, tenant["id"])
        ).fetchone()

        if ticket is None:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found"
            )

        return dict(ticket)


@app.patch("/tickets/{ticket_id}/close")
def close_ticket(ticket_id: int, tenant=Depends(get_tenant)):
    with database() as conn:
        cursor = conn.execute("""
            UPDATE tickets
            SET status = 'Closed'
            WHERE id = ? AND tenant_id = ?
        """, (ticket_id, tenant["id"]))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found"
            )

        ticket = conn.execute(
            "SELECT * FROM tickets WHERE id = ? AND tenant_id = ?",
            (ticket_id, tenant["id"])
        ).fetchone()

        return dict(ticket)
