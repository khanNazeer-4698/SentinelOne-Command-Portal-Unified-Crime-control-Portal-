"""Crime Case domain hierarchy (Inheritance, Composition, Polymorphism)."""

from __future__ import annotations

from typing import Any
import uuid

from src.exceptions import ValidationError
from src.models.base import TrackableRecord
from src.models.evidence import EvidenceItem


class CrimeCase(TrackableRecord):
    """Base criminal investigation case tracked across departments."""

    PRIORITY_WEIGHTS = {"LOW": 25, "MEDIUM": 50, "HIGH": 75, "CRITICAL": 92}

    def __init__(
        self,
        title: str,
        description: str,
        department_id: str,
        crime_type: str = "THEFT",
        complainant_name: str = "Anonymous",
        complainant_contact: str = "",
        fir_number: str = "",
        priority: str = "MEDIUM",
        status: str | None = None,
        assigned_officer_id: str | None = None,
        location: str = "",
        suspects: list[dict[str, str]] | None = None,
        record_id: str | None = None,
        created_at: str | None = None,
        updated_at: str | None = None,
    ) -> None:
        rid = record_id or f"CRM-{uuid.uuid4().hex[:6].upper()}"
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
        self.crime_type = (crime_type or "GENERAL").strip().upper()
        self.complainant_name = (complainant_name or "Anonymous").strip()
        self.complainant_contact = complainant_contact.strip()
        self.fir_number = fir_number.strip() or f"FIR-{rid[-6:]}"
        self._suspects: list[dict[str, str]] = list(suspects) if suspects else []
        self._evidence: list[EvidenceItem] = []

    @classmethod
    def record_category(cls) -> str:
        return "CRIME_CASE"

    @classmethod
    def allowed_statuses(cls) -> tuple[str, ...]:
        return (
            "REPORTED",
            "UNDER_INVESTIGATION",
            "FORENSICS_PENDING",
            "CHARGESHEET_FILED",
            "CLOSED_SOLVED",
            "CLOSED_UNSOLVED",
        )

    @classmethod
    def transition_map(cls) -> dict[str, tuple[str, ...]]:
        return {
            "REPORTED": ("UNDER_INVESTIGATION", "CLOSED_UNSOLVED"),
            "UNDER_INVESTIGATION": ("FORENSICS_PENDING", "CHARGESHEET_FILED", "CLOSED_SOLVED", "CLOSED_UNSOLVED"),
            "FORENSICS_PENDING": ("UNDER_INVESTIGATION", "CHARGESHEET_FILED"),
            "CHARGESHEET_FILED": ("CLOSED_SOLVED", "CLOSED_UNSOLVED"),
            "CLOSED_SOLVED": (),
            "CLOSED_UNSOLVED": (),
        }

    @property
    def suspects(self) -> list[dict[str, str]]:
        return list(self._suspects)

    @property
    def evidence_items(self) -> list[EvidenceItem]:
        return list(self._evidence)

    def add_suspect(self, name: str, alias: str = "", status: str = "AT_LARGE") -> dict[str, str]:
        if not name or not name.strip():
            raise ValidationError("Suspect name cannot be empty.")
        entry = {"name": name.strip(), "alias": alias.strip(), "status": status.strip().upper()}
        self._suspects.append(entry)
        self.add_timeline_event("Investigator", "SUSPECT_LINKED", f"{entry['name']} ({entry['status']})")
        return entry

    def attach_evidence(self, item: EvidenceItem) -> None:
        self._evidence.append(item)
        self.add_timeline_event(item.collected_by, "EVIDENCE_ATTACHED", f"{item.evidence_id}: {item.label}")

    def calculate_urgency_score(self) -> int:
        base = self.PRIORITY_WEIGHTS[self.priority]
        if self.status in ("REPORTED", "FORENSICS_PENDING"):
            base += 5
        if self.is_closed():
            return 0
        return min(100, base)

    def get_sla_hours(self) -> int:
        return {"CRITICAL": 12, "HIGH": 24, "MEDIUM": 72, "LOW": 168}[self.priority]

    def get_required_checklist(self) -> list[str]:
        return [
            "Register FIR and record complainant statement",
            "Secure crime scene & catalog physical/digital evidence",
            "Assign investigating officer & interview witnesses",
            "Submit forensic/lab requests if applicable",
            "File final report or chargesheet",
        ]

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "crime_type": self.crime_type,
                "complainant_name": self.complainant_name,
                "complainant_contact": self.complainant_contact,
                "fir_number": self.fir_number,
                "suspects": self.suspects,
                "evidence_count": len(self._evidence),
                "evidence_items": [e.to_dict() for e in self._evidence],
            }
        )
        return data


class CyberCrimeCase(CrimeCase):
    """Specialized criminal case for cyber fraud, phishing, and digital forensics."""

    def __init__(self, *args: Any, digital_artifacts: str = "", financial_loss: float = 0.0, **kwargs: Any) -> None:
        kwargs.setdefault("crime_type", "CYBER_FRAUD")
        super().__init__(*args, **kwargs)
        self.digital_artifacts = digital_artifacts.strip()
        self.financial_loss = max(0.0, float(financial_loss or 0.0))

    def calculate_urgency_score(self) -> int:
        score = super().calculate_urgency_score()
        if not self.is_closed() and self.financial_loss >= 10000:
            score = min(100, score + 8)
        return score

    def get_sla_hours(self) -> int:
        # Cyber trails degrade quickly; tighter SLA than standard cases
        return max(6, super().get_sla_hours() // 2)

    def get_required_checklist(self) -> list[str]:
        return [
            "Freeze linked bank accounts / payment gateways (Golden Hour)",
            "Preserve IP logs, headers, and device forensic image",
            "Coordinate with Cyber Forensics & Telecom Cell",
            "Track financial trail and issue platform takedown notice",
            "Compile digital evidence certificate & chargesheet",
        ]

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "digital_artifacts": self.digital_artifacts,
                "financial_loss": self.financial_loss,
            }
        )
        return data


class MissingPersonCase(CrimeCase):
    """High-sensitivity missing person / abduction tracking case."""

    def __init__(self, *args: Any, subject_age: int = 0, last_seen_details: str = "", **kwargs: Any) -> None:
        kwargs.setdefault("crime_type", "MISSING_PERSON")
        super().__init__(*args, **kwargs)
        self.subject_age = max(0, int(subject_age or 0))
        self.last_seen_details = last_seen_details.strip()

    def calculate_urgency_score(self) -> int:
        if self.is_closed():
            return 0
        # Minors and seniors receive automatic urgency elevation
        score = super().calculate_urgency_score()
        if 0 < self.subject_age < 18 or self.subject_age >= 65:
            return min(100, max(score, 90))
        return min(100, score + 6)

    def get_sla_hours(self) -> int:
        return 12

    def get_required_checklist(self) -> list[str]:
        return [
            "Broadcast Missing Person Alert across all patrol & border units",
            "Inspect nearby CCTV corridors from last known location",
            "Obtain telecom CDR / last tower dump authorization",
            "Cross-check hospital admissions and shelter registries",
            "Record family DNA/medical identifiers if unresolved > 48h",
        ]

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "subject_age": self.subject_age,
                "last_seen_details": self.last_seen_details,
            }
        )
        return data
