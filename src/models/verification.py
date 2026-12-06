"""Police Verification Request domain hierarchy (Polymorphic verification workflows)."""

from __future__ import annotations

from typing import Any
import uuid

from src.exceptions import ValidationError
from src.models.base import TrackableRecord


class VerificationRequest(TrackableRecord):
    """Base class for Police Clearance & Background Verification workflows."""

    VERIFICATION_TYPES = ("PASSPORT", "EMPLOYMENT", "TENANT", "ARMS_LICENSE", "CHARACTER")

    def __init__(
        self,
        title: str,
        description: str,
        department_id: str,
        applicant_name: str,
        applicant_id_number: str,
        verification_type: str = "PASSPORT",
        applicant_phone: str = "",
        priority: str = "MEDIUM",
        status: str | None = None,
        assigned_officer_id: str | None = None,
        location: str = "",
        criminal_record_hit: bool = False,
        address_verified: bool = False,
        identity_verified: bool = False,
        record_id: str | None = None,
        created_at: str | None = None,
        updated_at: str | None = None,
    ) -> None:
        if not applicant_name or not applicant_name.strip():
            raise ValidationError("Applicant name is required for verification.")
        if not applicant_id_number or not applicant_id_number.strip():
            raise ValidationError("Applicant ID / reference number is required.")

        rid = record_id or f"VER-{uuid.uuid4().hex[:6].upper()}"
        super().__init__(
            record_id=rid,
            title=title,
            description=description,
            department_id=department_id,
            priority=priority,
            status=status,
            assigned_officer_id=assigned_officer_id,
            location=location,
            created_at=created_at,
            updated_at=updated_at,
        )
        normalized_type = (verification_type or "CHARACTER").strip().upper()
        if normalized_type not in self.VERIFICATION_TYPES:
            raise ValidationError(
                f"Invalid verification type '{verification_type}'. Must be one of {self.VERIFICATION_TYPES}."
            )
        self.verification_type = normalized_type
        self.applicant_name = applicant_name.strip()
        self.applicant_id_number = applicant_id_number.strip().upper()
        self.applicant_phone = applicant_phone.strip()
        self.criminal_record_hit = bool(criminal_record_hit)
        self.address_verified = bool(address_verified)
        self.identity_verified = bool(identity_verified)

    @classmethod
    def record_category(cls) -> str:
        return "POLICE_VERIFICATION"

    @classmethod
    def allowed_statuses(cls) -> tuple[str, ...]:
        return (
            "SUBMITTED",
            "DOCUMENT_CHECK",
            "FIELD_VERIFICATION",
            "CRIMINAL_SCREENING",
            "APPROVED",
            "REJECTED",
        )

    @classmethod
    def transition_map(cls) -> dict[str, tuple[str, ...]]:
        return {
            "SUBMITTED": ("DOCUMENT_CHECK", "REJECTED"),
            "DOCUMENT_CHECK": ("FIELD_VERIFICATION", "CRIMINAL_SCREENING", "REJECTED"),
            "FIELD_VERIFICATION": ("CRIMINAL_SCREENING", "APPROVED", "REJECTED"),
            "CRIMINAL_SCREENING": ("APPROVED", "REJECTED"),
            "APPROVED": (),
            "REJECTED": (),
        }

    def update_checks(
        self,
        identity_verified: bool | None = None,
        address_verified: bool | None = None,
        criminal_record_hit: bool | None = None,
        actor: str = "Verifier",
    ) -> None:
        if identity_verified is not None:
            self.identity_verified = bool(identity_verified)
        if address_verified is not None:
            self.address_verified = bool(address_verified)
        if criminal_record_hit is not None:
            self.criminal_record_hit = bool(criminal_record_hit)
        self.add_timeline_event(
            actor,
            "CHECKS_UPDATED",
            (
                f"ID={self.identity_verified}, Address={self.address_verified}, "
                f"CriminalHit={self.criminal_record_hit}"
            ),
        )

    def calculate_urgency_score(self) -> int:
        if self.is_closed():
            return 0
        weights = {"LOW": 20, "MEDIUM": 45, "HIGH": 70, "CRITICAL": 88}
        score = weights[self.priority]
        if self.criminal_record_hit:
            score = min(100, score + 15)
        return score

    def get_sla_hours(self) -> int:
        return 48 if self.priority in ("HIGH", "CRITICAL") else 120

    def get_required_checklist(self) -> list[str]:
        return [
            "Validate government-issued identity documents",
            "Run national crime & warrant database screening",
            "Conduct local police station jurisdiction check",
            "Issue digital verification clearance certificate",
        ]

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "verification_type": self.verification_type,
                "applicant_name": self.applicant_name,
                "applicant_id_number": self.applicant_id_number,
                "applicant_phone": self.applicant_phone,
                "criminal_record_hit": self.criminal_record_hit,
                "address_verified": self.address_verified,
                "identity_verified": self.identity_verified,
            }
        )
        return data


class PassportVerification(VerificationRequest):
    """Specialized verification for passport issuance with mandatory field address check."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["verification_type"] = "PASSPORT"
        super().__init__(*args, **kwargs)

    def get_sla_hours(self) -> int:
        return 72

    def get_required_checklist(self) -> list[str]:
        return [
            "Verify passport file & Aadhaar/National ID match",
            "Physical beat-constable visit to residential address",
            "Confirm minimum 1-year residence history & neighbor witnesses",
            "Check pending court summons / lookout circulars",
            "Dispatch clearance to Regional Passport Office",
        ]


class EmploymentVerification(VerificationRequest):
    """Background clearance for government, defense, or corporate onboarding."""

    def __init__(self, *args: Any, employer_name: str = "", **kwargs: Any) -> None:
        kwargs["verification_type"] = "EMPLOYMENT"
        super().__init__(*args, **kwargs)
        self.employer_name = employer_name.strip()

    def get_required_checklist(self) -> list[str]:
        return [
            "Verify applicant identity & previous residential addresses",
            "Screen criminal & cyber-offense registries",
            "Validate prior employment / character references",
            "Transmit signed Police Clearance Certificate (PCC) to employer",
        ]

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["employer_name"] = self.employer_name
        return data


class ArmsLicenseVerification(VerificationRequest):
    """High-scrutiny verification for firearm/arms license applicants."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["verification_type"] = "ARMS_LICENSE"
        kwargs.setdefault("priority", "HIGH")
        super().__init__(*args, **kwargs)

    def calculate_urgency_score(self) -> int:
        if self.is_closed():
            return 0
        return min(100, super().calculate_urgency_score() + 10)

    def get_required_checklist(self) -> list[str]:
        return [
            "Assess threat perception & justification documentation",
            "Full criminal, domestic-dispute, and psych-fitness screening",
            "Verify safe-storage inspection at applicant premises",
            "Obtain Superintendent / District Magistrate counter-approval",
        ]
