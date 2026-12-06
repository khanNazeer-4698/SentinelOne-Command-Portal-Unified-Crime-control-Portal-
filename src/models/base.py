"""Abstract base classes and mixins demonstrating core OOP principles."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any
import uuid

from src.exceptions import InvalidTransitionError, ValidationError


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AuditableMixin:
    """Mixin providing immutable creation/update timestamps and an internal audit trail."""

    def __init__(self, created_at: str | None = None, updated_at: str | None = None) -> None:
        now = utc_now_iso()
        self._created_at: str = created_at or now
        self._updated_at: str = updated_at or now
        self._timeline: list[dict[str, str]] = []

    @property
    def created_at(self) -> str:
        return self._created_at

    @property
    def updated_at(self) -> str:
        return self._updated_at

    @property
    def timeline(self) -> list[dict[str, str]]:
        """Return a shallow copy of timeline events to protect internal state (encapsulation)."""
        return list(self._timeline)

    def add_timeline_event(self, actor: str, action: str, details: str = "") -> dict[str, str]:
        event = {
            "timestamp": utc_now_iso(),
            "actor": actor.strip() or "System",
            "action": action.strip(),
            "details": details.strip(),
        }
        self._timeline.append(event)
        self._updated_at = event["timestamp"]
        return event

    def load_timeline(self, events: list[dict[str, str]]) -> None:
        self._timeline = list(events)


class Person(ABC):
    """Abstract base class for all individuals tracked in the policing ecosystem."""

    def __init__(
        self,
        full_name: str,
        phone: str = "",
        email: str = "",
        address: str = "",
        person_id: str | None = None,
    ) -> None:
        self._person_id = person_id or f"PER-{uuid.uuid4().hex[:8].upper()}"
        self.full_name = full_name
        self.phone = phone
        self.email = email
        self.address = address

    @property
    def person_id(self) -> str:
        return self._person_id

    @property
    def full_name(self) -> str:
        return self._full_name

    @full_name.setter
    def full_name(self, value: str) -> None:
        cleaned = (value or "").strip()
        if len(cleaned) < 2:
            raise ValidationError("Full name must be at least 2 characters long.")
        self._full_name = cleaned

    @abstractmethod
    def get_role(self) -> str:
        """Return the domain role of the person."""

    @abstractmethod
    def get_role_summary(self) -> str:
        """Return a concise human-readable role summary."""

    def to_dict(self) -> dict[str, Any]:
        return {
            "person_id": self._person_id,
            "full_name": self._full_name,
            "phone": self.phone,
            "email": self.email,
            "address": self.address,
            "role": self.get_role(),
            "role_summary": self.get_role_summary(),
        }

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self._person_id!r}, name={self._full_name!r})"


class TrackableRecord(AuditableMixin, ABC):
    """Abstract base class for all trackable cases and police verification workflows.

    Demonstrates abstraction, encapsulation (validated state transitions), and polymorphism
    (priority scoring, SLA deadlines, required checklists, and serialized summaries).
    """

    VALID_PRIORITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")

    def __init__(
        self,
        record_id: str,
        title: str,
        description: str,
        department_id: str,
        priority: str = "MEDIUM",
        status: str | None = None,
        assigned_officer_id: str | None = None,
        location: str = "",
        created_at: str | None = None,
        updated_at: str | None = None,
    ) -> None:
        super().__init__(created_at=created_at, updated_at=updated_at)
        self._record_id = record_id
        self.title = title
        self.description = description
        self._department_id = department_id
        self._priority = "MEDIUM"
        self.priority = priority
        self._assigned_officer_id = assigned_officer_id
        self.location = location.strip()
        default_status = self.allowed_statuses()[0]
        self._status = status if status is not None else default_status
        if self._status not in self.allowed_statuses():
            raise ValidationError(
                f"Status '{self._status}' is invalid for {self.__class__.__name__}."
            )

    @property
    def record_id(self) -> str:
        return self._record_id

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value: str) -> None:
        cleaned = (value or "").strip()
        if len(cleaned) < 3:
            raise ValidationError("Record title must be at least 3 characters.")
        self._title = cleaned

    @property
    def description(self) -> str:
        return self._description

    @description.setter
    def description(self, value: str) -> None:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValidationError("Description cannot be empty.")
        self._description = cleaned

    @property
    def department_id(self) -> str:
        return self._department_id

    @property
    def priority(self) -> str:
        return self._priority

    @priority.setter
    def priority(self, value: str) -> None:
        normalized = (value or "").strip().upper()
        if normalized not in self.VALID_PRIORITIES:
            raise ValidationError(
                f"Invalid priority '{value}'. Must be one of {self.VALID_PRIORITIES}."
            )
        self._priority = normalized

    @property
    def status(self) -> str:
        return self._status

    @property
    def assigned_officer_id(self) -> str | None:
        return self._assigned_officer_id

    def assign_officer(self, officer_id: str, actor: str = "Dispatcher") -> None:
        if not officer_id or not officer_id.strip():
            raise ValidationError("Officer ID cannot be empty.")
        self._assigned_officer_id = officer_id.strip()
        self.add_timeline_event(actor, "OFFICER_ASSIGNED", f"Assigned to {self._assigned_officer_id}")

    def transfer_department(self, new_department_id: str, reason: str, actor: str = "Supervisor") -> None:
        if not new_department_id or not new_department_id.strip():
            raise ValidationError("Target department ID is required.")
        old_dept = self._department_id
        self._department_id = new_department_id.strip()
        self.add_timeline_event(
            actor,
            "DEPARTMENT_TRANSFER",
            f"Transferred from {old_dept} to {self._department_id}: {reason}",
        )

    def transition_status(self, target_status: str, actor: str = "System", note: str = "") -> None:
        normalized = (target_status or "").strip().upper()
        allowed_next = self.transition_map().get(self._status, ())
        if normalized not in allowed_next:
            raise InvalidTransitionError(self._record_id, self._status, normalized)
        previous = self._status
        self._status = normalized
        detail = f"{previous} -> {normalized}"
        if note:
            detail += f" | {note}"
        self.add_timeline_event(actor, "STATUS_CHANGED", detail)

    @classmethod
    @abstractmethod
    def record_category(cls) -> str:
        """High-level category ('CRIME_CASE' or 'POLICE_VERIFICATION')."""

    @classmethod
    @abstractmethod
    def allowed_statuses(cls) -> tuple[str, ...]:
        """Return ordered tuple of valid lifecycle statuses."""

    @classmethod
    @abstractmethod
    def transition_map(cls) -> dict[str, tuple[str, ...]]:
        """Return state machine mapping current_status -> allowed next statuses."""

    @abstractmethod
    def calculate_urgency_score(self) -> int:
        """Polymorphic urgency/priority index (0-100) used to sort work queues."""

    @abstractmethod
    def get_required_checklist(self) -> list[str]:
        """Polymorphic list of standard operating steps for this record type."""

    @abstractmethod
    def get_sla_hours(self) -> int:
        """Target SLA turnaround time in hours."""

    def is_closed(self) -> bool:
        return not self.transition_map().get(self._status, ())

    def get_sla_status(self) -> dict[str, Any]:
        """Compute live SLA countdown status using polymorphic get_sla_hours()."""
        sla_hours = self.get_sla_hours()
        if self.is_closed():
            return {
                "sla_hours": sla_hours,
                "elapsed_hours": 0.0,
                "remaining_hours": 0.0,
                "state": "COMPLETED",
                "label": "Closed within workflow",
            }
        try:
            created_dt = datetime.fromisoformat(self._created_at.replace("Z", "+00:00"))
        except ValueError:
            created_dt = datetime.now(timezone.utc)
        elapsed_hours = max(0.0, (datetime.now(timezone.utc) - created_dt).total_seconds() / 3600.0)
        remaining_hours = sla_hours - elapsed_hours

        if remaining_hours < 0:
            state = "OVERDUE"
            label = f"OVERDUE +{abs(remaining_hours):.1f}h"
        elif remaining_hours <= max(2.0, sla_hours * 0.25):
            state = "AT_RISK"
            label = f"{remaining_hours:.1f}h left"
        else:
            state = "ON_TRACK"
            label = f"{remaining_hours:.1f}h left"

        return {
            "sla_hours": sla_hours,
            "elapsed_hours": round(elapsed_hours, 2),
            "remaining_hours": round(remaining_hours, 2),
            "state": state,
            "label": label,
        }

    def get_oop_metadata(self) -> dict[str, Any]:
        """Expose runtime OOP introspection (class, MRO, polymorphic methods) for inspection."""
        return {
            "class_name": self.__class__.__name__,
            "module": self.__class__.__module__,
            "mro": [cls.__name__ for cls in self.__class__.__mro__ if cls is not object],
            "category": self.record_category(),
            "urgency_score": self.calculate_urgency_score(),
            "sla_hours": self.get_sla_hours(),
            "checklist_count": len(self.get_required_checklist()),
            "allowed_transitions": list(self.transition_map().get(self._status, ())),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "record_id": self._record_id,
            "record_type": self.__class__.__name__,
            "category": self.record_category(),
            "title": self._title,
            "description": self._description,
            "department_id": self._department_id,
            "priority": self._priority,
            "status": self._status,
            "assigned_officer_id": self._assigned_officer_id,
            "location": self.location,
            "urgency_score": self.calculate_urgency_score(),
            "sla_hours": self.get_sla_hours(),
            "sla_status": self.get_sla_status(),
            "checklist": self.get_required_checklist(),
            "allowed_next_statuses": list(self.transition_map().get(self._status, ())),
            "is_closed": self.is_closed(),
            "created_at": self._created_at,
            "updated_at": self._updated_at,
            "timeline": self.timeline,
        }

    def __lt__(self, other: TrackableRecord) -> bool:
        """Enable priority-queue sorting by urgency score (descending via reverse=True)."""
        if not isinstance(other, TrackableRecord):
            return NotImplemented
        return self.calculate_urgency_score() < other.calculate_urgency_score()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, TrackableRecord):
            return False
        return self._record_id == other._record_id

    def __str__(self) -> str:
        return f"[{self._record_id}] {self._title} ({self._status}, urgency={self.calculate_urgency_score()})"
