"""Role-Based Access Control (RBAC) Policies using the Policy / Strategy Pattern."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.exceptions import DepartmentAccessError, ValidationError
from src.models.base import TrackableRecord
from src.models.department import InterDepartmentTask


class PermissionPolicy(ABC):
    """Abstract RBAC policy defining strict visibility and action boundaries for each role."""

    @property
    @abstractmethod
    def role_id(self) -> str: ...

    @property
    @abstractmethod
    def display_name(self) -> str: ...

    @property
    @abstractmethod
    def default_department_id(self) -> str | None: ...

    @property
    @abstractmethod
    def summary(self) -> str: ...

    @property
    def has_full_access(self) -> bool:
        """Only Commissioner and Head of Department have unrestricted access across all modules."""
        return False

    @property
    @abstractmethod
    def visible_views(self) -> list[str]: ...

    @abstractmethod
    def can_view_record(
        self,
        record: TrackableRecord,
        officer_id: str,
        officer_dept_id: str,
        linked_task_record_ids: set[str] | None = None,
    ) -> bool: ...

    @abstractmethod
    def assert_can_create_record(self, category: str, target_department_id: str, officer_dept_id: str) -> None: ...

    @abstractmethod
    def assert_can_transition_record(
        self, record: TrackableRecord, target_status: str, officer_id: str, officer_dept_id: str
    ) -> None: ...

    @abstractmethod
    def assert_can_transfer_department(self) -> None: ...

    @abstractmethod
    def assert_can_assign_officer(self) -> None: ...

    @abstractmethod
    def assert_can_manage_evidence(self) -> None: ...

    @abstractmethod
    def assert_can_screen_verification(self) -> None: ...

    @abstractmethod
    def assert_can_advance_task(self, task: InterDepartmentTask, officer_dept_id: str) -> None: ...

    def capabilities(self) -> dict[str, Any]:
        return {
            "has_full_access": self.has_full_access,
            "visible_views": self.visible_views,
            "can_create_crime": self.role_id in ("COMMISSIONER", "DEPARTMENT_HEAD", "INVESTIGATOR"),
            "can_create_verification": self.role_id in ("COMMISSIONER", "DEPARTMENT_HEAD", "VERIFICATION_OFFICER"),
            "can_simulate_incident": self.has_full_access,
            "can_manage_officers": self.has_full_access,
            "can_view_audit": self.has_full_access,
            "can_assign_or_transfer": self.has_full_access,
            "can_manage_evidence": self.role_id in ("COMMISSIONER", "DEPARTMENT_HEAD", "INVESTIGATOR", "FORENSICS"),
            "can_link_suspects": self.role_id in ("COMMISSIONER", "DEPARTMENT_HEAD", "INVESTIGATOR"),
            "can_screen_verification": self.role_id in ("COMMISSIONER", "DEPARTMENT_HEAD", "VERIFICATION_OFFICER"),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "role_id": self.role_id,
            "display_name": self.display_name,
            "default_department_id": self.default_department_id,
            "summary": self.summary,
            "capabilities": self.capabilities(),
        }


class _ExecutiveFullAccessPolicy(PermissionPolicy):
    """Shared full-access policy base for Commissioner and Head of Department."""

    @property
    def has_full_access(self) -> bool:
        return True

    @property
    def visible_views(self) -> list[str]:
        return ["overview", "mydesk", "crimes", "verifications", "tasks", "departments", "audit", "oop"]

    def can_view_record(
        self,
        record: TrackableRecord,
        officer_id: str,
        officer_dept_id: str,
        linked_task_record_ids: set[str] | None = None,
    ) -> bool:
        return True

    def assert_can_create_record(self, category: str, target_department_id: str, officer_dept_id: str) -> None:
        return None

    def assert_can_transition_record(
        self, record: TrackableRecord, target_status: str, officer_id: str, officer_dept_id: str
    ) -> None:
        return None

    def assert_can_transfer_department(self) -> None:
        return None

    def assert_can_assign_officer(self) -> None:
        return None

    def assert_can_manage_evidence(self) -> None:
        return None

    def assert_can_screen_verification(self) -> None:
        return None

    def assert_can_advance_task(self, task: InterDepartmentTask, officer_dept_id: str) -> None:
        return None


class CommissionerPolicy(_ExecutiveFullAccessPolicy):
    """Full unified command authority across all departments and workflows."""

    @property
    def role_id(self) -> str:
        return "COMMISSIONER"

    @property
    def display_name(self) -> str:
        return "Commissioner (Full Command)"

    @property
    def default_department_id(self) -> str | None:
        return "DEPT-CMD"

    @property
    def summary(self) -> str:
        return "Unrestricted executive access across every department, workflow, officer registry, and audit chain."


class DepartmentHeadPolicy(_ExecutiveFullAccessPolicy):
    """Head of Department executive authority with full cross-module visibility and control."""

    @property
    def role_id(self) -> str:
        return "DEPARTMENT_HEAD"

    @property
    def display_name(self) -> str:
        return "Head of Department (Full Access)"

    @property
    def default_department_id(self) -> str | None:
        return None

    @property
    def summary(self) -> str:
        return "Department Head with full command access across crime cases, verifications, tasks, and audits."


class InvestigatorPolicy(PermissionPolicy):
    """Crime Branch / Cyber / Missing Persons Investigator — strictly scoped to their own crime workflow."""

    @property
    def role_id(self) -> str:
        return "INVESTIGATOR"

    @property
    def display_name(self) -> str:
        return "Crime & Cyber Investigator"

    @property
    def default_department_id(self) -> str | None:
        return "DEPT-CRIME"

    @property
    def summary(self) -> str:
        return "Access restricted to your department's Crime Cases, suspects, evidence logging, and unit tasks."

    @property
    def visible_views(self) -> list[str]:
        return ["mydesk", "crimes", "tasks"]

    def can_view_record(
        self,
        record: TrackableRecord,
        officer_id: str,
        officer_dept_id: str,
        linked_task_record_ids: set[str] | None = None,
    ) -> bool:
        if record.record_category() != "CRIME_CASE":
            return False
        if record.department_id == officer_dept_id or record.assigned_officer_id == officer_id:
            return True
        return bool(linked_task_record_ids and record.record_id in linked_task_record_ids)

    def assert_can_create_record(self, category: str, target_department_id: str, officer_dept_id: str) -> None:
        if category != "CRIME_CASE":
            raise DepartmentAccessError("Investigators can only register Crime Cases.")
        if target_department_id != officer_dept_id:
            raise DepartmentAccessError(f"Investigators can only create cases inside their own department ({officer_dept_id}).")

    def assert_can_transition_record(
        self, record: TrackableRecord, target_status: str, officer_id: str, officer_dept_id: str
    ) -> None:
        if not self.can_view_record(record, officer_id, officer_dept_id):
            raise DepartmentAccessError("Investigators can only update Crime Cases within their own department/assignment.")

    def assert_can_transfer_department(self) -> None:
        raise DepartmentAccessError("Only the Commissioner or Head of Department can transfer cases across departments.")

    def assert_can_assign_officer(self) -> None:
        raise DepartmentAccessError("Only the Commissioner or Head of Department can assign or reassign officers.")

    def assert_can_manage_evidence(self) -> None:
        return None

    def assert_can_screen_verification(self) -> None:
        raise DepartmentAccessError("Only Verification Officers, Head of Department, or Commissioner can screen verifications.")

    def assert_can_advance_task(self, task: InterDepartmentTask, officer_dept_id: str) -> None:
        if task.to_department_id != officer_dept_id:
            raise DepartmentAccessError(f"You can only update inter-department tasks routed to {officer_dept_id}.")


class ForensicAnalystPolicy(PermissionPolicy):
    """Forensics & Ballistics Lab Lead — strictly scoped to Forensics tasks & evidence custody."""

    @property
    def role_id(self) -> str:
        return "FORENSICS"

    @property
    def display_name(self) -> str:
        return "Forensics Lab Lead"

    @property
    def default_department_id(self) -> str | None:
        return "DEPT-FORENSIC"

    @property
    def summary(self) -> str:
        return "Access restricted to Forensics Lab tasks and evidence chain-of-custody."

    @property
    def visible_views(self) -> list[str]:
        return ["mydesk", "tasks"]

    def can_view_record(
        self,
        record: TrackableRecord,
        officer_id: str,
        officer_dept_id: str,
        linked_task_record_ids: set[str] | None = None,
    ) -> bool:
        if record.department_id == officer_dept_id or record.assigned_officer_id == officer_id:
            return True
        return bool(linked_task_record_ids and record.record_id in linked_task_record_ids)

    def assert_can_create_record(self, category: str, target_department_id: str, officer_dept_id: str) -> None:
        raise DepartmentAccessError("Forensics Lab Lead cannot originate FIRs or Verification requests.")

    def assert_can_transition_record(
        self, record: TrackableRecord, target_status: str, officer_id: str, officer_dept_id: str
    ) -> None:
        raise DepartmentAccessError("Forensics Lab Lead cannot change overall case or verification lifecycle status.")

    def assert_can_transfer_department(self) -> None:
        raise DepartmentAccessError("Only the Commissioner or Head of Department can transfer case ownership.")

    def assert_can_assign_officer(self) -> None:
        raise DepartmentAccessError("Only the Commissioner or Head of Department can assign officers.")

    def assert_can_manage_evidence(self) -> None:
        return None

    def assert_can_screen_verification(self) -> None:
        raise DepartmentAccessError("Forensics Lab Lead cannot update police verification checks.")

    def assert_can_advance_task(self, task: InterDepartmentTask, officer_dept_id: str) -> None:
        if task.to_department_id != officer_dept_id:
            raise DepartmentAccessError(f"Forensics Lab can only advance tasks routed to {officer_dept_id}.")


class VerificationOfficerPolicy(PermissionPolicy):
    """Police Verification & Clearance Unit — strictly scoped to Police Verifications."""

    @property
    def role_id(self) -> str:
        return "VERIFICATION_OFFICER"

    @property
    def display_name(self) -> str:
        return "Verification & Clearance Officer"

    @property
    def default_department_id(self) -> str | None:
        return "DEPT-VERIF"

    @property
    def summary(self) -> str:
        return "Access restricted to Police Verification & Clearance workflows and unit tasks."

    @property
    def visible_views(self) -> list[str]:
        return ["mydesk", "verifications", "tasks"]

    def can_view_record(
        self,
        record: TrackableRecord,
        officer_id: str,
        officer_dept_id: str,
        linked_task_record_ids: set[str] | None = None,
    ) -> bool:
        if record.record_category() != "POLICE_VERIFICATION":
            return False
        if record.department_id == officer_dept_id or record.assigned_officer_id == officer_id:
            return True
        return bool(linked_task_record_ids and record.record_id in linked_task_record_ids)

    def assert_can_create_record(self, category: str, target_department_id: str, officer_dept_id: str) -> None:
        if category != "POLICE_VERIFICATION":
            raise DepartmentAccessError("Verification Officers can only register Police Verification requests.")
        if target_department_id != officer_dept_id:
            raise DepartmentAccessError(f"Verification Officers can only create requests in {officer_dept_id}.")

    def assert_can_transition_record(
        self, record: TrackableRecord, target_status: str, officer_id: str, officer_dept_id: str
    ) -> None:
        if not self.can_view_record(record, officer_id, officer_dept_id):
            raise DepartmentAccessError("Verification Officers can only transition their own unit's verification requests.")

    def assert_can_transfer_department(self) -> None:
        raise DepartmentAccessError("Only the Commissioner or Head of Department can transfer ownership.")

    def assert_can_assign_officer(self) -> None:
        raise DepartmentAccessError("Only the Commissioner or Head of Department can assign officers.")

    def assert_can_manage_evidence(self) -> None:
        raise DepartmentAccessError("Verification Officers cannot log or transfer criminal evidence.")

    def assert_can_screen_verification(self) -> None:
        return None

    def assert_can_advance_task(self, task: InterDepartmentTask, officer_dept_id: str) -> None:
        if task.to_department_id != officer_dept_id:
            raise DepartmentAccessError(f"Verification Officers can only advance tasks assigned to {officer_dept_id}.")


class RolePolicyRegistry:
    """Registry resolving role IDs to PermissionPolicy instances."""

    POLICIES: dict[str, PermissionPolicy] = {
        "COMMISSIONER": CommissionerPolicy(),
        "DEPARTMENT_HEAD": DepartmentHeadPolicy(),
        "INVESTIGATOR": InvestigatorPolicy(),
        "FORENSICS": ForensicAnalystPolicy(),
        "VERIFICATION_OFFICER": VerificationOfficerPolicy(),
    }

    @classmethod
    def get(cls, role_id: str | None) -> PermissionPolicy:
        key = (role_id or "COMMISSIONER").strip().upper()
        policy = cls.POLICIES.get(key)
        if not policy:
            raise ValidationError(f"Unknown RBAC role '{role_id}'. Valid roles: {list(cls.POLICIES)}")
        return policy

    @classmethod
    def list_policies(cls) -> list[dict[str, Any]]:
        return [p.to_dict() for p in cls.POLICIES.values()]
