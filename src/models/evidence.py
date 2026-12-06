"""Evidence and Tamper-Evident Chain-of-Custody domain model (Composition + SHA-256 chaining)."""

from __future__ import annotations

import hashlib
import json
from typing import Any
import uuid

from src.exceptions import ValidationError
from src.models.base import utc_now_iso


class EvidenceItem:
    """Physical or digital evidence item with an append-only, SHA-256 hash-chained custody log."""

    VALID_TYPES = ("PHYSICAL", "DIGITAL", "DOCUMENT", "FORENSIC_SAMPLE", "CCTV_FOOTAGE")
    VALID_STATUSES = ("COLLECTED", "IN_TRANSIT", "IN_FORENSIC_LAB", "IN_VAULT", "PRESENTED_IN_COURT")
    GENESIS_HASH = "0" * 64

    def __init__(
        self,
        record_id: str,
        label: str,
        evidence_type: str,
        collected_by: str,
        storage_location: str = "Central Evidence Locker",
        status: str = "COLLECTED",
        notes: str = "",
        evidence_id: str | None = None,
        collected_at: str | None = None,
        custody_log: list[dict[str, str]] | None = None,
    ) -> None:
        if not label or not label.strip():
            raise ValidationError("Evidence label is required.")
        normalized_type = (evidence_type or "PHYSICAL").strip().upper()
        if normalized_type not in self.VALID_TYPES:
            raise ValidationError(f"Invalid evidence type '{evidence_type}'.")
        normalized_status = (status or "COLLECTED").strip().upper()
        if normalized_status not in self.VALID_STATUSES:
            raise ValidationError(f"Invalid evidence status '{status}'.")

        self.evidence_id = evidence_id or f"EVD-{uuid.uuid4().hex[:6].upper()}"
        self.record_id = record_id.strip()
        self.label = label.strip()
        self.evidence_type = normalized_type
        self.collected_by = collected_by.strip()
        self.storage_location = storage_location.strip()
        self._status = normalized_status
        self.notes = notes.strip()
        self.collected_at = collected_at or utc_now_iso()

        if custody_log:
            self._custody_log = [dict(e) for e in custody_log]
        else:
            self._custody_log = []
            self._append_hashed_entry(
                timestamp=self.collected_at,
                handler=self.collected_by,
                location=self.storage_location,
                status=self._status,
                remarks="Initial seizure and logging",
            )

    @staticmethod
    def _compute_entry_hash(evidence_id: str, prev_hash: str, entry_core: dict[str, str]) -> str:
        payload = json.dumps(
            {
                "evidence_id": evidence_id,
                "prev_hash": prev_hash,
                "timestamp": entry_core["timestamp"],
                "handler": entry_core["handler"],
                "location": entry_core["location"],
                "status": entry_core["status"],
                "remarks": entry_core["remarks"],
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _append_hashed_entry(
        self,
        timestamp: str,
        handler: str,
        location: str,
        status: str,
        remarks: str,
    ) -> dict[str, str]:
        prev_hash = self._custody_log[-1].get("entry_hash", self.GENESIS_HASH) if self._custody_log else self.GENESIS_HASH
        core = {
            "timestamp": timestamp,
            "handler": handler,
            "location": location,
            "status": status,
            "remarks": remarks,
        }
        entry_hash = self._compute_entry_hash(self.evidence_id, prev_hash, core)
        entry = {**core, "prev_hash": prev_hash, "entry_hash": entry_hash}
        self._custody_log.append(entry)
        return entry

    @property
    def status(self) -> str:
        return self._status

    @property
    def custody_log(self) -> list[dict[str, str]]:
        return [dict(e) for e in self._custody_log]

    @property
    def head_hash(self) -> str:
        if not self._custody_log:
            return self.GENESIS_HASH
        return self._custody_log[-1].get("entry_hash", self.GENESIS_HASH)

    def transfer_custody(
        self,
        new_handler: str,
        new_location: str,
        new_status: str,
        remarks: str = "",
    ) -> dict[str, str]:
        normalized_status = new_status.strip().upper()
        if normalized_status not in self.VALID_STATUSES:
            raise ValidationError(f"Invalid evidence status '{new_status}'.")
        if not new_handler.strip() or not new_location.strip():
            raise ValidationError("Handler and storage location are required for custody transfer.")
        self._status = normalized_status
        self.storage_location = new_location.strip()
        return self._append_hashed_entry(
            timestamp=utc_now_iso(),
            handler=new_handler.strip(),
            location=self.storage_location,
            status=self._status,
            remarks=remarks.strip() or "Custody updated",
        )

    def verify_custody_integrity(self) -> dict[str, Any]:
        """Verify every link in the SHA-256 custody hash chain."""
        expected_prev = self.GENESIS_HASH
        for idx, entry in enumerate(self._custody_log):
            if entry.get("prev_hash") != expected_prev:
                return {
                    "valid": False,
                    "evidence_id": self.evidence_id,
                    "entries_checked": idx + 1,
                    "reason": f"Broken prev_hash link at entry #{idx + 1}",
                    "head_hash": self.head_hash,
                }
            recomputed = self._compute_entry_hash(self.evidence_id, expected_prev, entry)
            if entry.get("entry_hash") != recomputed:
                return {
                    "valid": False,
                    "evidence_id": self.evidence_id,
                    "entries_checked": idx + 1,
                    "reason": f"Hash mismatch (tampering detected) at entry #{idx + 1}",
                    "head_hash": self.head_hash,
                }
            expected_prev = recomputed
        return {
            "valid": True,
            "evidence_id": self.evidence_id,
            "entries_checked": len(self._custody_log),
            "reason": "All custody chain links verified intact.",
            "head_hash": self.head_hash,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "record_id": self.record_id,
            "label": self.label,
            "evidence_type": self.evidence_type,
            "collected_by": self.collected_by,
            "storage_location": self.storage_location,
            "status": self._status,
            "notes": self.notes,
            "collected_at": self.collected_at,
            "head_hash": self.head_hash,
            "integrity_valid": self.verify_custody_integrity()["valid"],
            "custody_log": self.custody_log,
        }
