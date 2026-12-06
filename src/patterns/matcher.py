"""Automated Cross-Registry Suspect & Criminal-Hit Matcher (Specification Pattern)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Sequence

from src.models.base import TrackableRecord
from src.models.crime_case import CrimeCase
from src.models.verification import VerificationRequest


@dataclass(frozen=True)
class MatchHit:
    """Represents a cross-registry match discovered between two records."""

    rule_name: str
    matched_record_id: str
    matched_record_title: str
    matched_field: str
    matched_value: str
    severity: str
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_name": self.rule_name,
            "matched_record_id": self.matched_record_id,
            "matched_record_title": self.matched_record_title,
            "matched_field": self.matched_field,
            "matched_value": self.matched_value,
            "severity": self.severity,
            "summary": self.summary,
        }


def _normalize(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def _normalize_phone(value: str) -> str:
    digits = "".join(ch for ch in (value or "") if ch.isdigit())
    return digits[-10:] if len(digits) >= 10 else digits


class MatchRule(ABC):
    """Abstract Specification rule evaluating cross-registry risk links."""

    @abstractmethod
    def evaluate(self, target: TrackableRecord, corpus: Sequence[TrackableRecord]) -> list[MatchHit]:
        """Return all hits between target and other records in corpus."""


class SuspectNameMatchRule(MatchRule):
    """Matches verification applicant names against linked suspects (or vice versa)."""

    def evaluate(self, target: TrackableRecord, corpus: Sequence[TrackableRecord]) -> list[MatchHit]:
        hits: list[MatchHit] = []
        if isinstance(target, VerificationRequest):
            applicant = _normalize(target.applicant_name)
            if len(applicant) < 3:
                return hits
            for rec in corpus:
                if rec.record_id == target.record_id or not isinstance(rec, CrimeCase):
                    continue
                for suspect in rec.suspects:
                    sname = _normalize(suspect.get("name", ""))
                    salias = _normalize(suspect.get("alias", ""))
                    if applicant and (applicant == sname or (salias and applicant == salias) or (len(sname) >= 4 and applicant in sname)):
                        hits.append(
                            MatchHit(
                                rule_name="SuspectNameMatchRule",
                                matched_record_id=rec.record_id,
                                matched_record_title=rec.title,
                                matched_field="suspect_name",
                                matched_value=suspect.get("name", ""),
                                severity="CRITICAL",
                                summary=f"Applicant '{target.applicant_name}' matches suspect '{suspect.get('name')}' in {rec.record_id}.",
                            )
                        )
        elif isinstance(target, CrimeCase):
            for suspect in target.suspects:
                sname = _normalize(suspect.get("name", ""))
                if len(sname) < 3:
                    continue
                for rec in corpus:
                    if rec.record_id == target.record_id or not isinstance(rec, VerificationRequest):
                        continue
                    applicant = _normalize(rec.applicant_name)
                    if applicant and (applicant == sname or sname in applicant or applicant in sname):
                        hits.append(
                            MatchHit(
                                rule_name="SuspectNameMatchRule",
                                matched_record_id=rec.record_id,
                                matched_record_title=rec.title,
                                matched_field="applicant_name",
                                matched_value=rec.applicant_name,
                                severity="CRITICAL",
                                summary=f"Suspect '{suspect.get('name')}' matches verification applicant in {rec.record_id}.",
                            )
                        )
        return hits


class PhoneMatchRule(MatchRule):
    """Matches phone numbers shared across crime complainants and verification applicants."""

    def evaluate(self, target: TrackableRecord, corpus: Sequence[TrackableRecord]) -> list[MatchHit]:
        hits: list[MatchHit] = []
        target_phone = ""
        if isinstance(target, VerificationRequest):
            target_phone = _normalize_phone(target.applicant_phone)
        elif isinstance(target, CrimeCase):
            target_phone = _normalize_phone(target.complainant_contact)

        if len(target_phone) < 7:
            return hits

        for rec in corpus:
            if rec.record_id == target.record_id:
                continue
            other_phone = ""
            if isinstance(rec, VerificationRequest):
                other_phone = _normalize_phone(rec.applicant_phone)
            elif isinstance(rec, CrimeCase):
                other_phone = _normalize_phone(rec.complainant_contact)
            if other_phone and other_phone == target_phone:
                hits.append(
                    MatchHit(
                        rule_name="PhoneMatchRule",
                        matched_record_id=rec.record_id,
                        matched_record_title=rec.title,
                        matched_field="phone",
                        matched_value=target_phone,
                        severity="HIGH",
                        summary=f"Contact number ending {target_phone[-4:]} is also linked to {rec.record_id}.",
                    )
                )
        return hits


class IdNumberMatchRule(MatchRule):
    """Detects duplicate or previously flagged applicant ID numbers across verifications."""

    def evaluate(self, target: TrackableRecord, corpus: Sequence[TrackableRecord]) -> list[MatchHit]:
        hits: list[MatchHit] = []
        if not isinstance(target, VerificationRequest):
            return hits
        target_id = _normalize(target.applicant_id_number)
        if not target_id:
            return hits
        for rec in corpus:
            if rec.record_id == target.record_id or not isinstance(rec, VerificationRequest):
                continue
            if _normalize(rec.applicant_id_number) == target_id and (rec.criminal_record_hit or rec.status == "REJECTED"):
                hits.append(
                    MatchHit(
                        rule_name="IdNumberMatchRule",
                        matched_record_id=rec.record_id,
                        matched_record_title=rec.title,
                        matched_field="applicant_id_number",
                        matched_value=target.applicant_id_number,
                        severity="HIGH",
                        summary=f"ID '{target.applicant_id_number}' previously flagged/rejected in {rec.record_id}.",
                    )
                )
        return hits


class CompositeRegistryMatcher:
    """Runs all registered MatchRule specifications against a record."""

    def __init__(self, rules: Sequence[MatchRule] | None = None) -> None:
        self._rules: list[MatchRule] = list(rules) if rules else [
            SuspectNameMatchRule(),
            PhoneMatchRule(),
            IdNumberMatchRule(),
        ]

    def find_matches(self, target: TrackableRecord, corpus: Sequence[TrackableRecord]) -> list[MatchHit]:
        hits: list[MatchHit] = []
        for rule in self._rules:
            hits.extend(rule.evaluate(target, corpus))
        return hits
