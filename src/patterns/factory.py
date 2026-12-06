"""Factory pattern for instantiating polymorphic CrimeCase and VerificationRequest objects."""

from __future__ import annotations

from typing import Any

from src.exceptions import ValidationError
from src.models.base import TrackableRecord
from src.models.crime_case import CrimeCase, CyberCrimeCase, MissingPersonCase
from src.models.verification import (
    ArmsLicenseVerification,
    EmploymentVerification,
    PassportVerification,
    VerificationRequest,
)


class RecordFactory:
    """Centralized Factory creating the appropriate subclass from raw dictionary payloads."""

    @staticmethod
    def create_record(payload: dict[str, Any]) -> TrackableRecord:
        category = (payload.get("category") or "").strip().upper()
        record_type = (payload.get("record_type") or "").strip()

        if category == "CRIME_CASE" or record_type in ("CrimeCase", "CyberCrimeCase", "MissingPersonCase"):
            return RecordFactory._create_crime_case(payload, record_type)

        if category == "POLICE_VERIFICATION" or record_type in (
            "VerificationRequest",
            "PassportVerification",
            "EmploymentVerification",
            "ArmsLicenseVerification",
        ):
            return RecordFactory._create_verification(payload, record_type)

        raise ValidationError(
            "Unable to determine record category. Specify category as 'CRIME_CASE' or 'POLICE_VERIFICATION'."
        )

    @staticmethod
    def _create_crime_case(payload: dict[str, Any], record_type: str) -> CrimeCase:
        crime_type = (payload.get("crime_type") or "GENERAL").strip().upper()
        common = {
            "record_id": payload.get("record_id"),
            "title": payload.get("title", ""),
            "description": payload.get("description", ""),
            "department_id": payload.get("department_id", "DEPT-CRIME"),
            "crime_type": crime_type,
            "complainant_name": payload.get("complainant_name", "Anonymous"),
            "complainant_contact": payload.get("complainant_contact", ""),
            "fir_number": payload.get("fir_number", ""),
            "priority": payload.get("priority", "MEDIUM"),
            "status": payload.get("status"),
            "assigned_officer_id": payload.get("assigned_officer_id"),
            "location": payload.get("location", ""),
            "suspects": payload.get("suspects"),
            "created_at": payload.get("created_at"),
            "updated_at": payload.get("updated_at"),
        }

        if record_type == "CyberCrimeCase" or crime_type in ("CYBER_FRAUD", "CYBER_CRIME", "PHISHING"):
            return CyberCrimeCase(
                **common,
                digital_artifacts=payload.get("digital_artifacts", ""),
                financial_loss=float(payload.get("financial_loss") or 0.0),
            )

        if record_type == "MissingPersonCase" or crime_type == "MISSING_PERSON":
            return MissingPersonCase(
                **common,
                subject_age=int(payload.get("subject_age") or 0),
                last_seen_details=payload.get("last_seen_details", ""),
            )

        return CrimeCase(**common)

    @staticmethod
    def _create_verification(payload: dict[str, Any], record_type: str) -> VerificationRequest:
        vtype = (payload.get("verification_type") or "CHARACTER").strip().upper()
        common = {
            "record_id": payload.get("record_id"),
            "title": payload.get("title", ""),
            "description": payload.get("description", ""),
            "department_id": payload.get("department_id", "DEPT-VERIF"),
            "applicant_name": payload.get("applicant_name", ""),
            "applicant_id_number": payload.get("applicant_id_number", ""),
            "verification_type": vtype,
            "applicant_phone": payload.get("applicant_phone", ""),
            "priority": payload.get("priority", "MEDIUM"),
            "status": payload.get("status"),
            "assigned_officer_id": payload.get("assigned_officer_id"),
            "location": payload.get("location", ""),
            "criminal_record_hit": bool(payload.get("criminal_record_hit", False)),
            "address_verified": bool(payload.get("address_verified", False)),
            "identity_verified": bool(payload.get("identity_verified", False)),
            "created_at": payload.get("created_at"),
            "updated_at": payload.get("updated_at"),
        }

        if record_type == "PassportVerification" or vtype == "PASSPORT":
            return PassportVerification(**common)
        if record_type == "EmploymentVerification" or vtype == "EMPLOYMENT":
            return EmploymentVerification(**common, employer_name=payload.get("employer_name", ""))
        if record_type == "ArmsLicenseVerification" or vtype == "ARMS_LICENSE":
            return ArmsLicenseVerification(**common)
        return VerificationRequest(**common)
