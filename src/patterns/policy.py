"""Role-Based Access Control (RBAC) Policies using the Policy / Strategy Pattern."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.exceptions import DepartmentAccessError, ValidationError
from src.models.base import TrackableRecord
from src.models.department import InterDepartmentTask


class PermissionPolicy(ABC):
    """Abstract RBAC policy defining what an active station/department role may perform."""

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

    @abstractmethod
    def assert_can_create_record(self, category: str) -> None: ...

    @abstractmethod
    def assert_can_transition_record(self, record: TrackableRecord, target_status: str) -> None: ...

    @abstractmethod
    def assert_can_transfer_department(self) -> None: ...

    @abstractmethod
    def assert_can_manage_evidence(self) -> None: ...

    @abstractmethod
    def assert_can_screen_verification(self) -> None: ...

    @abstractmethod
    def assert_can_advance_task(self, task: InterDepartmentTask) -> None: ...

    def to_dict(self) -> dict[str, Any]:
        return {
            "role_id": self.role_id,
            "display_name": self.display_name,
            "default_department_id": self.default_department_id,
            "summary": self.summary,
        }


class CommissionerPolicy(PermissionPolicy):
    """Full unified command authority across all departments and workflows."""

    @property
    def role_id(self) -> str:
        return "COMMISSIONER"

    @property
    def display_name(self) -> str:
        return "Commissioner (Full Command)"

    @property
    def default_department_id(self) -> str | None:
        return None

    @property
    def summary(self) -> str:
        return "Unrestricted command over Crime, Cyber, Forensics, Verification & Transfers."

    def assert_can_create_record(self, category: str) -> None:
        return None

    def assert_can_transition_record(self, record: TrackableRecord, target_status: str) -> None:
        return None

    def assert_can_transfer_department(self) -> None:
        return None

    def assert_can_manage_evidence(self) -> None:
        return None

    def assert_can_screen_verification(self) -> None:
        return None

    def assert_can_advance_task(self, task: InterDepartmentTask) -> None:
        return None


class InvestigatorPolicy(PermissionPolicy):
    """Crime Branch / Cyber / Missing Persons Investigator authority."""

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
        return "Can register & investigate crime cases, log evidence, and link suspects; cannot approve police verifications."

    def assert_can_create_record(self, category: str) -> None:
        if category == "POLICE_VERIFICATION":
            raise DepartmentAccessError("Investigator role cannot register Police Verification requests.")

    def assert_can_transition_record(self, record: TrackableRecord, target_status: str) -> None:
        if record.record_category() == "POLICE_VERIFICATION":
            raise DepartmentAccessError("Investigators cannot approve or alter Police Verification workflows.")

    def assert_can_transfer_department(self) -> None:
        return None

    def assert_can_manage_evidence(self) -> None:
        return None

    def assert_can_screen_verification(self) -> None:
        raise DepartmentAccessError("Only Verification Officers or the Commissioner can update verification screening checks.")

    def assert_can_advance_task(self, task: InterDepartmentTask) -> None:
        if task.to_department_id == "DEPT-FORENSIC":
            raise DepartmentAccessError("Only Forensics Lab Lead or Commissioner can complete Forensics Lab tasks.")


class ForensicAnalystPolicy(PermissionPolicy):
    """Forensics & Ballistics Lab Lead authority."""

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
        return "Manages evidence chain-of-custody and Forensics tasks; cannot close FIRs or approve verifications."

    def assert_can_create_record(self, category: str) -> None:
        raise DepartmentAccessError("Forensics Lab Lead cannot originate FIRs or Verification requests.")

    def assert_can_transition_record(self, record: TrackableRecord, target_status: str) -> None:
        raise DepartmentAccessError("Forensics Lab Lead cannot change overall case or verification lifecycle status.")

    def assert_can_transfer_department(self) -> None:
        raise DepartmentAccessError("Forensics Lab Lead cannot transfer case ownership across departments.")

    def assert_can_manage_evidence(self) -> None:
        return None

    def assert_can_screen_verification(self) -> None:
        raise DepartmentAccessError("Forensics Lab Lead cannot update police verification checks.")

    def assert_can_advance_task(self, task: InterDepartmentTask) -> None:
        if task.to_department_id != "DEPT-FORENSIC":
            raise DepartmentAccessError(f"Forensics Lab can only advance tasks routed to DEPT-FORENSIC (not {task.to_department_id}).")


class VerificationOfficerPolicy(PermissionPolicy):
    """Police Verification & Clearance Unit authority."""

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
        return "Processes and approves/rejects Police Verifications; cannot modify Crime Cases or Forensic evidence."

    def assert_can_create_record(self, category: str) -> None:
        if category == "CRIME_CASE":
            raise DepartmentAccessError("Verification Officers cannot register criminal FIR cases.")

    def assert_can_transition_record(self, record: TrackableRecord, target_status: str) -> None:
        if record.record_category() != "POLICE_VERIFICATION":
            raise DepartmentAccessError("Verification Officers can only transition Police Verification records.")

    def assert_can_transfer_department(self) -> None:
        return None

    def assert_can_manage_evidence(self) -> None:
        raise DepartmentAccessError("Verification Officers cannot log or transfer criminal evidence.")

    def assert_can_screen_verification(self) -> None:
        return None

    def assert_can_advance_task(self, task: InterDepartmentTask) -> None:
        if task.to_department_id != "DEPT-VERIF":
            raise DepartmentAccessError("Verification Officers can only advance tasks assigned to DEPT-VERIF.")


class RolePolicyRegistry:
    """Registry resolving role IDs to PermissionPolicy instances."""

    POLICIES: dict[str, PermissionPolicy] = {
        "COMMISSIONER": CommissionerPolicy(),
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
