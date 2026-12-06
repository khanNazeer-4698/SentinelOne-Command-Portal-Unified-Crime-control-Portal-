"""SQLite Repository implementation mapping domain objects to relational tables."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from src.models.base import TrackableRecord
from src.models.crime_case import CrimeCase
from src.models.department import Department, InterDepartmentTask
from src.models.evidence import EvidenceItem
from src.models.people import Officer
from src.patterns.factory import RecordFactory
from src.repositories.base_repo import BaseRepository


class SQLiteRepository(BaseRepository):
    """Concrete SQLite storage repository with full domain object rehydration."""

    def __init__(self, db_path: str | Path = "data/command_center.db") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS departments (
                    department_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    code TEXT NOT NULL,
                    head_title TEXT NOT NULL,
                    contact_ext TEXT DEFAULT '',
                    description TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS officers (
                    person_id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    badge_number TEXT UNIQUE NOT NULL,
                    rank TEXT NOT NULL,
                    department_id TEXT NOT NULL,
                    specialization TEXT DEFAULT '',
                    active INTEGER DEFAULT 1,
                    phone TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    role_id TEXT NOT NULL DEFAULT 'INVESTIGATOR',
                    password_hash TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS records (
                    record_id TEXT PRIMARY KEY,
                    record_type TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    department_id TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    assigned_officer_id TEXT,
                    location TEXT DEFAULT '',
                    payload_json TEXT NOT NULL,
                    timeline_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS evidence (
                    evidence_id TEXT PRIMARY KEY,
                    record_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    evidence_type TEXT NOT NULL,
                    collected_by TEXT NOT NULL,
                    storage_location TEXT NOT NULL,
                    status TEXT NOT NULL,
                    notes TEXT DEFAULT '',
                    collected_at TEXT NOT NULL,
                    custody_log_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inter_dept_tasks (
                    task_id TEXT PRIMARY KEY,
                    record_id TEXT NOT NULL,
                    from_department_id TEXT NOT NULL,
                    to_department_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    instructions TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    assigned_officer_id TEXT,
                    resolution_note TEXT DEFAULT '',
                    timeline_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    record_id TEXT NOT NULL,
                    department_id TEXT NOT NULL,
                    message TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    prev_hash TEXT NOT NULL DEFAULT '',
                    entry_hash TEXT NOT NULL DEFAULT ''
                );
                """
            )
            cols = {row["name"] for row in self._conn.execute("PRAGMA table_info(audit_logs)").fetchall()}
            if "prev_hash" not in cols:
                self._conn.execute("ALTER TABLE audit_logs ADD COLUMN prev_hash TEXT NOT NULL DEFAULT ''")
            if "entry_hash" not in cols:
                self._conn.execute("ALTER TABLE audit_logs ADD COLUMN entry_hash TEXT NOT NULL DEFAULT ''")
            off_cols = {row["name"] for row in self._conn.execute("PRAGMA table_info(officers)").fetchall()}
            if "role_id" not in off_cols:
                self._conn.execute("ALTER TABLE officers ADD COLUMN role_id TEXT NOT NULL DEFAULT 'INVESTIGATOR'")
            if "password_hash" not in off_cols:
                self._conn.execute("ALTER TABLE officers ADD COLUMN password_hash TEXT NOT NULL DEFAULT ''")

    def close(self) -> None:
        self._conn.close()

    def save_department(self, department: Department) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO departments (department_id, name, code, head_title, contact_ext, description)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(department_id) DO UPDATE SET
                    name=excluded.name,
                    code=excluded.code,
                    head_title=excluded.head_title,
                    contact_ext=excluded.contact_ext,
                    description=excluded.description
                """,
                (
                    department.department_id,
                    department.name,
                    department.code,
                    department.head_title,
                    department.contact_ext,
                    department.description,
                ),
            )

    def list_departments(self) -> list[Department]:
        rows = self._conn.execute("SELECT * FROM departments ORDER BY name").fetchall()
        return [
            Department(
                department_id=r["department_id"],
                name=r["name"],
                code=r["code"],
                head_title=r["head_title"],
                contact_ext=r["contact_ext"],
                description=r["description"],
            )
            for r in rows
        ]

    def get_department(self, department_id: str) -> Department | None:
        r = self._conn.execute(
            "SELECT * FROM departments WHERE department_id = ?", (department_id.strip().upper(),)
        ).fetchone()
        if not r:
            return None
        return Department(
            department_id=r["department_id"],
            name=r["name"],
            code=r["code"],
            head_title=r["head_title"],
            contact_ext=r["contact_ext"],
            description=r["description"],
        )

    def save_officer(self, officer: Officer) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO officers (person_id, full_name, badge_number, rank, department_id, specialization, active, phone, email, role_id, password_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(person_id) DO UPDATE SET
                    full_name=excluded.full_name,
                    badge_number=excluded.badge_number,
                    rank=excluded.rank,
                    department_id=excluded.department_id,
                    specialization=excluded.specialization,
                    active=excluded.active,
                    phone=excluded.phone,
                    email=excluded.email,
                    role_id=excluded.role_id,
                    password_hash=excluded.password_hash
                """,
                (
                    officer.person_id,
                    officer.full_name,
                    officer.badge_number,
                    officer.rank,
                    officer.department_id,
                    officer.specialization,
                    1 if officer.active else 0,
                    officer.phone,
                    officer.email,
                    officer.role_id,
                    officer.password_hash,
                ),
            )

    def _row_to_officer(self, r: sqlite3.Row) -> Officer:
        keys = r.keys()
        stored_hash = r["password_hash"] if "password_hash" in keys and r["password_hash"] else None
        stored_role = r["role_id"] if "role_id" in keys and r["role_id"] else None
        return Officer(
            person_id=r["person_id"],
            full_name=r["full_name"],
            badge_number=r["badge_number"],
            rank=r["rank"],
            department_id=r["department_id"],
            specialization=r["specialization"],
            active=bool(r["active"]),
            phone=r["phone"],
            email=r["email"],
            role_id=stored_role,
            password_hash=stored_hash,
        )

    def list_officers(self, department_id: str | None = None) -> list[Officer]:
        if department_id:
            rows = self._conn.execute(
                "SELECT * FROM officers WHERE department_id = ? ORDER BY full_name",
                (department_id.strip().upper(),),
            ).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM officers ORDER BY full_name").fetchall()
        return [self._row_to_officer(r) for r in rows]

    def get_officer(self, officer_id: str) -> Officer | None:
        r = self._conn.execute("SELECT * FROM officers WHERE person_id = ?", (officer_id,)).fetchone()
        return self._row_to_officer(r) if r else None

    def get_officer_by_badge(self, badge_number: str) -> Officer | None:
        r = self._conn.execute(
            "SELECT * FROM officers WHERE UPPER(badge_number) = ?", (badge_number.strip().upper(),)
        ).fetchone()
        return self._row_to_officer(r) if r else None

    def save_record(self, record: TrackableRecord) -> None:
        full_dict = record.to_dict()
        timeline = full_dict.pop("timeline", [])
        full_dict.pop("evidence_items", None)
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO records (
                    record_id, record_type, category, title, description,
                    department_id, priority, status, assigned_officer_id,
                    location, payload_json, timeline_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_id) DO UPDATE SET
                    record_type=excluded.record_type,
                    category=excluded.category,
                    title=excluded.title,
                    description=excluded.description,
                    department_id=excluded.department_id,
                    priority=excluded.priority,
                    status=excluded.status,
                    assigned_officer_id=excluded.assigned_officer_id,
                    location=excluded.location,
                    payload_json=excluded.payload_json,
                    timeline_json=excluded.timeline_json,
                    updated_at=excluded.updated_at
                """,
                (
                    record.record_id,
                    record.__class__.__name__,
                    record.record_category(),
                    record.title,
                    record.description,
                    record.department_id,
                    record.priority,
                    record.status,
                    record.assigned_officer_id,
                    record.location,
                    json.dumps(full_dict),
                    json.dumps(timeline),
                    record.created_at,
                    record.updated_at,
                ),
            )

    def _row_to_record(self, r: sqlite3.Row) -> TrackableRecord:
        payload = json.loads(r["payload_json"])
        payload["record_id"] = r["record_id"]
        payload["record_type"] = r["record_type"]
        payload["category"] = r["category"]
        payload["status"] = r["status"]
        payload["department_id"] = r["department_id"]
        payload["assigned_officer_id"] = r["assigned_officer_id"]
        payload["priority"] = r["priority"]
        payload["created_at"] = r["created_at"]
        payload["updated_at"] = r["updated_at"]
        record = RecordFactory.create_record(payload)
        record.load_timeline(json.loads(r["timeline_json"]))
        if isinstance(record, CrimeCase):
            for ev in self.list_evidence_for_record(record.record_id):
                record._evidence.append(ev)
        return record

    def get_record(self, record_id: str) -> TrackableRecord | None:
        r = self._conn.execute("SELECT * FROM records WHERE record_id = ?", (record_id,)).fetchone()
        return self._row_to_record(r) if r else None

    def list_records(self) -> list[TrackableRecord]:
        rows = self._conn.execute("SELECT * FROM records ORDER BY updated_at DESC").fetchall()
        return [self._row_to_record(r) for r in rows]

    def save_evidence(self, evidence: EvidenceItem) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO evidence (
                    evidence_id, record_id, label, evidence_type, collected_by,
                    storage_location, status, notes, collected_at, custody_log_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(evidence_id) DO UPDATE SET
                    storage_location=excluded.storage_location,
                    status=excluded.status,
                    notes=excluded.notes,
                    custody_log_json=excluded.custody_log_json
                """,
                (
                    evidence.evidence_id,
                    evidence.record_id,
                    evidence.label,
                    evidence.evidence_type,
                    evidence.collected_by,
                    evidence.storage_location,
                    evidence.status,
                    evidence.notes,
                    evidence.collected_at,
                    json.dumps(evidence.custody_log),
                ),
            )

    def _row_to_evidence(self, r: sqlite3.Row) -> EvidenceItem:
        return EvidenceItem(
            evidence_id=r["evidence_id"],
            record_id=r["record_id"],
            label=r["label"],
            evidence_type=r["evidence_type"],
            collected_by=r["collected_by"],
            storage_location=r["storage_location"],
            status=r["status"],
            notes=r["notes"],
            collected_at=r["collected_at"],
            custody_log=json.loads(r["custody_log_json"]),
        )

    def list_evidence_for_record(self, record_id: str) -> list[EvidenceItem]:
        rows = self._conn.execute(
            "SELECT * FROM evidence WHERE record_id = ? ORDER BY collected_at DESC", (record_id,)
        ).fetchall()
        return [self._row_to_evidence(r) for r in rows]

    def get_evidence(self, evidence_id: str) -> EvidenceItem | None:
        r = self._conn.execute("SELECT * FROM evidence WHERE evidence_id = ?", (evidence_id,)).fetchone()
        return self._row_to_evidence(r) if r else None

    def save_task(self, task: InterDepartmentTask) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO inter_dept_tasks (
                    task_id, record_id, from_department_id, to_department_id,
                    title, instructions, priority, status, assigned_officer_id,
                    resolution_note, timeline_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    status=excluded.status,
                    assigned_officer_id=excluded.assigned_officer_id,
                    resolution_note=excluded.resolution_note,
                    timeline_json=excluded.timeline_json,
                    updated_at=excluded.updated_at
                """,
                (
                    task.task_id,
                    task.record_id,
                    task.from_department_id,
                    task.to_department_id,
                    task.title,
                    task.instructions,
                    task.priority,
                    task.status,
                    task.assigned_officer_id,
                    task.resolution_note,
                    json.dumps(task.timeline),
                    task.created_at,
                    task.updated_at,
                ),
            )

    def _row_to_task(self, r: sqlite3.Row) -> InterDepartmentTask:
        task = InterDepartmentTask(
            task_id=r["task_id"],
            record_id=r["record_id"],
            from_department_id=r["from_department_id"],
            to_department_id=r["to_department_id"],
            title=r["title"],
            instructions=r["instructions"],
            priority=r["priority"],
            status=r["status"],
            assigned_officer_id=r["assigned_officer_id"],
            created_at=r["created_at"],
            updated_at=r["updated_at"],
        )
        task.resolution_note = r["resolution_note"]
        task.load_timeline(json.loads(r["timeline_json"]))
        return task

    def list_tasks(
        self, record_id: str | None = None, department_id: str | None = None
    ) -> list[InterDepartmentTask]:
        query = "SELECT * FROM inter_dept_tasks WHERE 1=1"
        params: list[Any] = []
        if record_id:
            query += " AND record_id = ?"
            params.append(record_id)
        if department_id:
            dept = department_id.strip().upper()
            query += " AND (from_department_id = ? OR to_department_id = ?)"
            params.extend([dept, dept])
        query += " ORDER BY updated_at DESC"
        rows = self._conn.execute(query, params).fetchall()
        return [self._row_to_task(r) for r in rows]

    def get_task(self, task_id: str) -> InterDepartmentTask | None:
        r = self._conn.execute("SELECT * FROM inter_dept_tasks WHERE task_id = ?", (task_id,)).fetchone()
        return self._row_to_task(r) if r else None

    @staticmethod
    def _compute_audit_hash(prev_hash: str, log_entry: dict[str, Any]) -> str:
        payload = json.dumps(
            {
                "prev_hash": prev_hash,
                "timestamp": log_entry["timestamp"],
                "event_type": log_entry["event_type"],
                "record_id": log_entry["record_id"],
                "department_id": log_entry["department_id"],
                "message": log_entry["message"],
                "actor": log_entry["actor"],
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def save_audit_log(self, log_entry: dict[str, Any]) -> None:
        with self._conn:
            last = self._conn.execute(
                "SELECT entry_hash FROM audit_logs ORDER BY id DESC LIMIT 1"
            ).fetchone()
            prev_hash = last["entry_hash"] if last and last["entry_hash"] else "0" * 64
            entry_hash = self._compute_audit_hash(prev_hash, log_entry)
            self._conn.execute(
                """
                INSERT INTO audit_logs (timestamp, event_type, record_id, department_id, message, actor, prev_hash, entry_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    log_entry["timestamp"],
                    log_entry["event_type"],
                    log_entry["record_id"],
                    log_entry["department_id"],
                    log_entry["message"],
                    log_entry["actor"],
                    prev_hash,
                    entry_hash,
                ),
            )

    def list_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT timestamp, event_type, record_id, department_id, message, actor, prev_hash, entry_hash FROM audit_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def verify_audit_chain(self) -> dict[str, Any]:
        rows = self._conn.execute(
            "SELECT id, timestamp, event_type, record_id, department_id, message, actor, prev_hash, entry_hash FROM audit_logs ORDER BY id ASC"
        ).fetchall()
        expected_prev = "0" * 64
        for idx, row in enumerate(rows):
            entry = dict(row)
            if entry["prev_hash"] != expected_prev:
                return {
                    "valid": False,
                    "entries_checked": idx + 1,
                    "reason": f"Broken prev_hash at audit row #{entry['id']}",
                    "head_hash": entry["entry_hash"],
                }
            recomputed = self._compute_audit_hash(expected_prev, entry)
            if entry["entry_hash"] != recomputed:
                return {
                    "valid": False,
                    "entries_checked": idx + 1,
                    "reason": f"Hash mismatch at audit row #{entry['id']}",
                    "head_hash": entry["entry_hash"],
                }
            expected_prev = recomputed
        return {
            "valid": True,
            "entries_checked": len(rows),
            "reason": "All audit log entries SHA-256 verified intact.",
            "head_hash": expected_prev,
        }
