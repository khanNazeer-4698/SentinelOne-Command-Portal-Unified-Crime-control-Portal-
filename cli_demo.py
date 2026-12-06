"""Interactive CLI demonstration of the project's Object-Oriented Programming concepts."""

from __future__ import annotations

from src.exceptions import InvalidTransitionError
from src.patterns.exporter import CaseBriefTextExporter
from src.repositories.sqlite_repo import SQLiteRepository
from src.services.dashboard_service import CommandCenterService


def run_oop_demo() -> None:
    print("\n--- SentinelOne OOP Principles Live Demonstration ---\n")

    # 1. Repository & Service (Dependency Injection + Facade)
    repo = SQLiteRepository(":memory:")
    service = CommandCenterService(repository=repo, seed_demo=True)

    # 2. Polymorphism & Sorting via __lt__
    records = service.list_records(sort_by_urgency=True)
    print("1. Polymorphic Priority Queue (sorted via TrackableRecord.__lt__):")
    for rec in records:
        print(f"   - {rec} | Class={rec.__class__.__name__} | SLA={rec.get_sla_hours()}h")

    # 3. Factory Pattern creating specialized subclasses
    print("\n2. Factory Pattern creating CyberCrimeCase & PassportVerification:")
    cyber = service.create_record(
        {
            "category": "CRIME_CASE",
            "crime_type": "CYBER_FRAUD",
            "title": "SIM-Swap Corporate Account Takeover",
            "description": "Unauthorized SIM port used to bypass 2FA.",
            "department_id": "DEPT-CYBER",
            "priority": "HIGH",
            "financial_loss": 45000,
        },
        actor="Demo Operator",
    )
    print(f"   Created: {cyber!s} -> Checklist items: {len(cyber.get_required_checklist())}")

    # 4. Encapsulation & State Machine Enforcement
    print("\n3. Encapsulation & State Machine Validation:")
    try:
        service.transition_record_status(cyber.record_id, "CLOSED_SOLVED", actor="Demo")
    except InvalidTransitionError as exc:
        print(f"   Blocked invalid jump as expected -> {exc.message}")

    cyber = service.transition_record_status(cyber.record_id, "UNDER_INVESTIGATION", actor="Demo")
    print(f"   Valid transition applied -> New status: {cyber.status}")

    # 5. Strategy Pattern Export
    print("\n4. Strategy Pattern (CaseBriefTextExporter preview):")
    brief = CaseBriefTextExporter().export([cyber])
    print("\n".join(brief.splitlines()[:12]))
    print("\n--- Demo Complete ---\n")
    repo.close()


if __name__ == "__main__":
    run_oop_demo()
