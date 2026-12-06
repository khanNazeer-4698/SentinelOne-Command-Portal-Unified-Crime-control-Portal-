"""Person hierarchy demonstrating inheritance and polymorphism."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

from src.exceptions import ValidationError
from src.models.base import Person


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash an officer password using PBKDF2-HMAC-SHA256 with a random salt."""
    if not password or len(password) < 4:
        raise ValidationError("Officer password must be at least 4 characters.")
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), actual_salt.encode("utf-8"), 100_000).hex()
    return f"pbkdf2_sha256${actual_salt}${digest}"


def verify_password_hash(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    if not password or not stored_hash or "$" not in stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "pbkdf2_sha256":
        return False
    _, salt, expected_digest = parts
    candidate_digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return hmac.compare_digest(candidate_digest, expected_digest)


class Officer(Person):
    """Law enforcement officer belonging to a specific department with RBAC role and credentials."""

    VALID_ROLES = ("COMMISSIONER", "DEPARTMENT_HEAD", "INVESTIGATOR", "FORENSICS", "VERIFICATION_OFFICER")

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
        role_id: str | None = None,
        password: str | None = None,
        password_hash: str | None = None,
    ) -> None:
        super().__init__(full_name=full_name, phone=phone, email=email, person_id=person_id)
        if not badge_number or not badge_number.strip():
            raise ValidationError("Officer badge number is required.")
        self.badge_number = badge_number.strip().upper()
        self.rank = rank.strip() or "Inspector"
        self.department_id = department_id.strip().upper()
        self.specialization = specialization.strip()
        self.active = bool(active)

        inferred_role = role_id or self._infer_role_from_department(self.department_id)
        normalized_role = inferred_role.strip().upper()
        if normalized_role not in self.VALID_ROLES:
            raise ValidationError(f"Invalid officer role '{inferred_role}'.")
        self.role_id = normalized_role

        if password_hash:
            self._password_hash = password_hash
        elif password:
            self._password_hash = hash_password(password)
        else:
            self._password_hash = hash_password("officer123")

    @staticmethod
    def _infer_role_from_department(department_id: str) -> str:
        if department_id == "DEPT-FORENSIC":
            return "FORENSICS"
        if department_id == "DEPT-VERIF":
            return "VERIFICATION_OFFICER"
        if department_id == "ALL":
            return "COMMISSIONER"
        return "INVESTIGATOR"

    @property
    def password_hash(self) -> str:
        """Read-only hash accessor for repository persistence."""
        return self._password_hash

    def set_password(self, new_password: str) -> None:
        self._password_hash = hash_password(new_password)

    def verify_password(self, password: str) -> bool:
        return verify_password_hash(password, self._password_hash)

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
                "role_id": self.role_id,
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
