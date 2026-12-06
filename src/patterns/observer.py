"""Observer pattern for system-wide audit logs and high-priority operational alerts."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.models.base import utc_now_iso


class DomainEvent:
    """Immutable-style event payload emitted when records or tasks change state."""

    def __init__(self, event_type: str, record_id: str, department_id: str, message: str, actor: str = "System") -> None:
        self.timestamp = utc_now_iso()
        self.event_type = event_type
        self.record_id = record_id
        self.department_id = department_id
        self.message = message
        self.actor = actor

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "record_id": self.record_id,
            "department_id": self.department_id,
            "message": self.message,
            "actor": self.actor,
        }


class EventObserver(ABC):
    """Abstract Observer subscribed to Command Center events."""

    @abstractmethod
    def on_event(self, event: DomainEvent) -> None:
        """Handle an emitted domain event."""


class AuditLogObserver(EventObserver):
    """Records all domain events in memory (and optionally via callback to persistence)."""

    def __init__(self, persist_callback: Any = None) -> None:
        self._logs: list[dict[str, Any]] = []
        self._persist_callback = persist_callback

    @property
    def logs(self) -> list[dict[str, Any]]:
        return list(self._logs)

    def on_event(self, event: DomainEvent) -> None:
        payload = event.to_dict()
        self._logs.insert(0, payload)
        if len(self._logs) > 200:
            self._logs.pop()
        if self._persist_callback is not None:
            self._persist_callback(payload)


class HighPriorityAlertObserver(EventObserver):
    """Triggers immediate command-center alerts for critical crimes or flagged verifications."""

    def __init__(self) -> None:
        self._alerts: list[dict[str, Any]] = []

    @property
    def alerts(self) -> list[dict[str, Any]]:
        return list(self._alerts)

    def on_event(self, event: DomainEvent) -> None:
        if event.event_type in ("CRITICAL_RECORD_CREATED", "CRIMINAL_HIT_FLAGGED", "INTER_DEPT_ESCALATION"):
            self._alerts.insert(0, event.to_dict())
            if len(self._alerts) > 50:
                self._alerts.pop()


class EventBus:
    """Subject / Publisher managing subscribed observers."""

    def __init__(self) -> None:
        self._observers: list[EventObserver] = []

    def subscribe(self, observer: EventObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def publish(self, event: DomainEvent) -> None:
        for observer in self._observers:
            observer.on_event(event)
