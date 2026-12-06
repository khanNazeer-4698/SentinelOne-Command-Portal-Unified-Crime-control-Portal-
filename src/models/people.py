"""Person hierarchy demonstrating inheritance and polymorphism."""

from __future__ import annotations

from typing import Any

from src.exceptions import ValidationError
from src.models.base import Person


class Officer(Person):
    """Law enforcement officer belonging to a specific department."""

    def __init__(
        self,
        full_name: str,
        badge_number: str,
        rank: str,
        department_id: str,
        specialization: str = "General Duty",
        active: bool = True,
        phone: str = "",
        email: str = "",
        person_id: str | None = None,
    ) -> None:
        super().__init__(full_name=full_name, phone=phone, email=email, person_id=person_id)
        if not badge_number or not badge_number.strip():
            raise ValidationError("Officer badge number is required.")
        self.badge_number = badge_number.strip().upper()
        self.rank = rank.strip() or "Inspector"
        self.department_id = department_id.strip()
        self.specialization = specialization.strip()
        self.active = bool(active)

    def get_role(self) -> str:
        return "OFFICER"

    def get_role_summary(self) -> str:
        return f"{self.rank} (Badge #{self.badge_number}) — {self.specialization}"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "badge_number": self.badge_number,
                "rank": self.rank,
                "department_id": self.department_id,
                "specialization": self.specialization,
                "active": self.active,
            }
        )
        return data


class Citizen(Person):
    """Complainant, witness, or verification applicant."""

    def __init__(
        self,
        full_name: str,
        national_id: str = "",
        citizen_type: str = "APPLICANT",
        phone: str = "",
        email: str = "",
        address: str = "",
        person_id: str | None = None,
    ) -> None:
        super().__init__(
            full_name=full_name,
            phone=phone,
            email=email,
            address=address,
            person_id=person_id,
        )
        self.national_id = national_id.strip()
        self.citizen_type = citizen_type.strip().upper()

    def get_role(self) -> str:
        return self.citizen_type

    def get_role_summary(self) -> str:
        id_part = f"ID: {self.national_id}" if self.national_id else "No ID on file"
        return f"{self.citizen_type.title()} ({id_part})"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update({"national_id": self.national_id, "citizen_type": self.citizen_type})
        return data


class Suspect(Person):
    """Suspect or person of interest linked to a criminal case."""

    VALID_CUSTODY_STATES = ("AT_LARGE", "DETAINED", "ARRESTED", "BAIL", "CLEARED")

    def __init__(
        self,
        full_name: str,
        alias: str = "",
        custody_status: str = "AT_LARGE",
        risk_level: str = "MEDIUM",
        phone: str = "",
        address: str = "",
        person_id: str | None = None,
    ) -> None:
        super().__init__(full_name=full_name, phone=phone, address=address, person_id=person_id)
        self.alias = alias.strip()
        normalized = custody_status.strip().upper()
        if normalized not in self.VALID_CUSTODY_STATES:
            raise ValidationError(f"Invalid custody status '{custody_status}'.")
        self.custody_status = normalized
        self.risk_level = risk_level.strip().upper()

    def get_role(self) -> str:
        return "SUSPECT"

    def get_role_summary(self) -> str:
        alias_text = f" aka '{self.alias}'" if self.alias else ""
        return f"Suspect{alias_text} [{self.custody_status}, Risk: {self.risk_level}]"

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "alias": self.alias,
                "custody_status": self.custody_status,
                "risk_level": self.risk_level,
            }
        )
        return data
