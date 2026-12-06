"""Department and Inter-Department Collaboration Models."""

from __future__ import annotations

from typing import Any
import uuid

from src.exceptions import InvalidTransitionError, ValidationError
from src.models.base import AuditableMixin


class Department:
    """Represents a specialized police or public-service department."""

    def __init__(
        self,
        department_id: str,
        name: str,
        code: str,
        head_title: str,
        contact_ext: str = "",
        description: str = "",
    ) -> None:
        if not department_id or not name:
            raise ValidationError("Department ID and name are required.")
        self.department_id = department_id.strip().upper()
        self.name = name.strip()
        self.code = code.strip().upper()
        self.head_title = head_title.strip()
        self.contact_ext = contact_ext.strip()
        self.description = description.strip()

    def to_dict(self) -> dict[str, Any]:
        return {
            "department_id": self.department_id,
            "name": self.name,
            "code": self.code,
            "head_title": self.head_title,
            "contact_ext": self.contact_ext,
            "description": self.description,
        }

    def __repr__(self) -> str:
        return f"Department(id={self.department_id!r}, name={self.name!r})"


class InterDepartmentTask(AuditableMixin):
    """Represents a cross-department request/assistance ticket attached to a case or verification.

    Helps departments collaborate (e.g., Crime Branch requesting Forensics lab report
    or Verification Unit requesting Cyber Cell background check).
    """

    TRANSITIONS = {
        "PENDING": ("IN_PROGRESS", "BLOCKED", "COMPLETED"),
        "IN_PROGRESS": ("BLOCKED", "COMPLETED"),
        "BLOCKED": ("IN_PROGRESS", "COMPLETED"),
        "COMPLETED": (),
    }

    def __init__(
        self,
        record_id: str,
        from_department_id: str,
        to_department_id: str,
        title: str,
        instructions: str,
        priority: str = "MEDIUM",
        status: str = "PENDING",
        assigned_officer_id: str | None = None,
        task_id: str | None = None,
        created_at: str | None = None,
        updated_at: str | None = None,
    ) -> None:
        super().__init__(created_at=created_at, updated_at=updated_at)
        if not title.strip() or not instructions.strip():
            raise ValidationError("Inter-department task title and instructions are required.")
        self.task_id = task_id or f"TSK-{uuid.uuid4().hex[:6].upper()}"
        self.record_id = record_id.strip()
        self.from_department_id = from_department_id.strip().upper()
        self.to_department_id = to_department_id.strip().upper()
        self.title = title.strip()
        self.instructions = instructions.strip()
        self.priority = priority.strip().upper()
        self._status = status.strip().upper()
        if self._status not in self.TRANSITIONS:
            raise ValidationError(f"Invalid task status '{self._status}'.")
        self.assigned_officer_id = assigned_officer_id
        self.resolution_note = ""

    @property
    def status(self) -> str:
        return self._status

    def advance_status(self, target_status: str, resolution_note: str = "", actor: str = "Officer") -> None:
        normalized = target_status.strip().upper()
        if normalized not in self.TRANSITIONS.get(self._status, ()):
            raise InvalidTransitionError(self.task_id, self._status, normalized)
        prev = self._status
        self._status = normalized
        if resolution_note:
            self.resolution_note = resolution_note.strip()
        self.add_timeline_event(actor, "TASK_STATUS_CHANGED", f"{prev} -> {normalized}: {self.resolution_note}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "record_id": self.record_id,
            "from_department_id": self.from_department_id,
            "to_department_id": self.to_department_id,
            "title": self.title,
            "instructions": self.instructions,
            "priority": self.priority,
            "status": self._status,
            "assigned_officer_id": self.assigned_officer_id,
            "resolution_note": self.resolution_note,
            "allowed_next_statuses": list(self.TRANSITIONS.get(self._status, ())),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
