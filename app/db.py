"""SQLite 저장소 — 배치(업로드 1건)와 문항(질문+AI초안+선생님답변) 이력.

표준 라이브러리 sqlite3 만 사용(추가 의존성 없음). data/qa.db 에 저장하며
첫 접근 시 스키마를 자동 생성한다.
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "qa.db"

_lock = threading.Lock()

_SCHEMA = """
CREATE TABLE IF NOT EXISTS batches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    subject     TEXT NOT NULL,
    source_file TEXT,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id       INTEGER NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
    no             INTEGER,
    member_id      TEXT,
    name           TEXT,
    subject        TEXT,
    title          TEXT,
    body           TEXT,
    posted_at      TEXT,
    ai_answer      TEXT,
    teacher_answer TEXT,
    status         TEXT DEFAULT 'draft',
    updated_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_questions_batch ON questions(batch_id);
CREATE INDEX IF NOT EXISTS idx_batches_subject ON batches(subject);
"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init() -> None:
    with _lock, _connect() as con:
        con.executescript(_SCHEMA)


def save_batch(subject: str, source_file: str, items: list[dict[str, Any]]) -> int:
    """배치 + 문항들을 저장하고 batch_id 를 반환한다.

    items: [{no, member_id/memberId, name, subject, title, body, posted_at/date,
             ai_answer/aiAnswer, teacher_answer/teacherAnswer}]
    """
    init()
    ts = _now()
    with _lock, _connect() as con:
        cur = con.execute(
            "INSERT INTO batches(subject, source_file, created_at) VALUES(?,?,?)",
            (subject, source_file, ts))
        batch_id = int(cur.lastrowid)
        for it in items:
            ai = it.get("ai_answer", it.get("aiAnswer")) or ""
            teacher = it.get("teacher_answer", it.get("teacherAnswer")) or ""
            status = "reviewed" if teacher.strip() else ("draft" if ai.strip() else "empty")
            con.execute(
                """INSERT INTO questions
                   (batch_id, no, member_id, name, subject, title, body, posted_at,
                    ai_answer, teacher_answer, status, updated_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (batch_id,
                 it.get("no"),
                 it.get("member_id", it.get("memberId")),
                 it.get("name"),
                 it.get("subject") or subject,
                 it.get("title"),
                 it.get("body"),
                 it.get("posted_at", it.get("date")),
                 ai, teacher, status, ts))
        return batch_id


def list_batches(subject: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    init()
    with _lock, _connect() as con:
        if subject:
            rows = con.execute(
                """SELECT b.id, b.subject, b.source_file, b.created_at,
                          COUNT(q.id) AS n
                   FROM batches b LEFT JOIN questions q ON q.batch_id = b.id
                   WHERE b.subject = ?
                   GROUP BY b.id ORDER BY b.id DESC LIMIT ?""",
                (subject, limit)).fetchall()
        else:
            rows = con.execute(
                """SELECT b.id, b.subject, b.source_file, b.created_at,
                          COUNT(q.id) AS n
                   FROM batches b LEFT JOIN questions q ON q.batch_id = b.id
                   GROUP BY b.id ORDER BY b.id DESC LIMIT ?""",
                (limit,)).fetchall()
        return [dict(r) for r in rows]


def get_batch(batch_id: int) -> dict[str, Any] | None:
    init()
    with _lock, _connect() as con:
        b = con.execute("SELECT * FROM batches WHERE id = ?", (batch_id,)).fetchone()
        if not b:
            return None
        qs = con.execute(
            "SELECT * FROM questions WHERE batch_id = ? ORDER BY no, id", (batch_id,)
        ).fetchall()
        return {"batch": dict(b), "items": [dict(q) for q in qs]}
