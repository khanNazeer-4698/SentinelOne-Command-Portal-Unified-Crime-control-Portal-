"""Abstract Repository interface decoupling domain logic from database storage."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.models.base import TrackableRecord
from src.models.department import Department, InterDepartmentTask
from src.models.evidence import EvidenceItem
from src.models.people import Officer


class BaseRepository(ABC):
    """Abstract persistence contract."""

    @abstractmethod
    def save_department(self, department: Department) -> None: ...

    @abstractmethod
    def list_departments(self) -> list[Department]: ...

    @abstractmethod
    def get_department(self, department_id: str) -> Department | None: ...

    @abstractmethod
    def save_officer(self, officer: Officer) -> None: ...

    @abstractmethod
    def list_officers(self, department_id: str | None = None) -> list[Officer]: ...

    @abstractmethod
    def get_officer(self, officer_id: str) -> Officer | None: ...

    @abstractmethod
    def get_officer_by_badge(self, badge_number: str) -> Officer | None: ...

    @abstractmethod
    def save_record(self, record: TrackableRecord) -> None: ...

    @abstractmethod
    def get_record(self, record_id: str) -> TrackableRecord | None: ...

    @abstractmethod
    def list_records(self) -> list[TrackableRecord]: ...

    @abstractmethod
    def save_evidence(self, evidence: EvidenceItem) -> None: ...

    @abstractmethod
    def list_evidence_for_record(self, record_id: str) -> list[EvidenceItem]: ...

    @abstractmethod
    def get_evidence(self, evidence_id: str) -> EvidenceItem | None: ...

    @abstractmethod
    def save_task(self, task: InterDepartmentTask) -> None: ...

    @abstractmethod
    def list_tasks(self, record_id: str | None = None, department_id: str | None = None) -> list[InterDepartmentTask]: ...

    @abstractmethod
    def get_task(self, task_id: str) -> InterDepartmentTask | None: ...

    @abstractmethod
    def save_audit_log(self, log_entry: dict[str, Any]) -> None: ...

    @abstractmethod
    def list_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]: ...

    @abstractmethod
    def verify_audit_chain(self) -> dict[str, Any]: ...
