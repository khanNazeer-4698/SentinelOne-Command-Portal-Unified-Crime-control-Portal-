"""Application Service orchestrating crime cases, verifications, RBAC, matching, and analytics."""

from __future__ import annotations

from typing import Any
import uuid

from src.exceptions import AuthenticationError, RecordNotFoundError, ValidationError
from src.models.base import TrackableRecord
from src.models.crime_case import CrimeCase
from src.models.department import Department, InterDepartmentTask
from src.models.evidence import EvidenceItem
from src.models.people import Officer
from src.models.verification import VerificationRequest
from src.patterns.document_template import DocumentRendererFactory
from src.patterns.exporter import (
    CSVReportExporter,
    CaseBriefTextExporter,
    JSONReportExporter,
    ReportExporter,
)
from src.patterns.factory import RecordFactory
from src.patterns.matcher import CompositeRegistryMatcher, MatchHit
from src.patterns.observer import (
    AuditLogObserver,
    DomainEvent,
    EventBus,
    HighPriorityAlertObserver,
)
from src.patterns.policy import RolePolicyRegistry
from src.repositories.base_repo import BaseRepository


class CommandCenterService:
    """Facade & Coordinator uniting all policing workflows into a single dashboard backend."""

    EXPORTERS: dict[str, ReportExporter] = {
        "json": JSONReportExporter(),
        "csv": CSVReportExporter(),
        "txt": CaseBriefTextExporter(),
    }

    def __init__(self, repository: BaseRepository, seed_demo: bool = True) -> None:
        self._repo = repository
        self._event_bus = EventBus()
        self._audit_observer = AuditLogObserver(persist_callback=self._repo.save_audit_log)
        self._alert_observer = HighPriorityAlertObserver()
        self._matcher = CompositeRegistryMatcher()
        self._event_bus.subscribe(self._audit_observer)
        self._event_bus.subscribe(self._alert_observer)
        if seed_demo and not self._repo.list_departments():
            self.seed_sample_data()
        elif seed_demo and not self._repo.get_officer_by_badge("CMD-0001"):
            if not self._repo.get_department("DEPT-CMD"):
                self._repo.save_department(
                    Department(
                        "DEPT-CMD",
                        "Central Command Headquarters",
                        "HQ",
                        "Police Commissioner",
                        "Ext-001",
                        "Unified executive command overseeing all policing and verification departments.",
                    )
                )
            self._repo.save_officer(
                Officer(
                    "Comm. Meera Deshpande",
                    "CMD-0001",
                    "Commissioner",
                    "DEPT-CMD",
                    "Unified Command",
                    person_id="OFF-000",
                    role_id="COMMISSIONER",
                    password="command123",
                )
            )

    def _require_record(self, record_id: str) -> TrackableRecord:
        record = self._repo.get_record(record_id)
        if not record:
            raise RecordNotFoundError("Record", record_id)
        return record

    def _require_department(self, department_id: str) -> Department:
        dept = self._repo.get_department(department_id)
        if not dept:
            raise RecordNotFoundError("Department", department_id)
        return dept

    def _require_officer(self, officer_id: str) -> Officer:
        officer = self._repo.get_officer(officer_id)
        if not officer:
            raise RecordNotFoundError("Officer", officer_id)
        return officer

    # ---- Authentication & Personalized Officer Workspaces ----

    def authenticate_officer(self, badge_number: str, password: str) -> Officer:
        officer = self._repo.get_officer_by_badge((badge_number or "").strip())
        if not officer or not officer.active or not officer.verify_password(password or ""):
            raise AuthenticationError("Invalid badge number or password.")
        self._event_bus.publish(
            DomainEvent(
                event_type="OFFICER_LOGIN",
                record_id=officer.person_id,
                department_id=officer.department_id,
                message=f"{officer.rank} {officer.full_name} signed in ({officer.role_id})",
                actor=officer.badge_number,
            )
        )
        return officer

    def get_officer_by_id(self, officer_id: str) -> Officer | None:
        return self._repo.get_officer(officer_id)

    def get_officer_workspace(self, officer_id: str) -> dict[str, Any]:
        officer = self._require_officer(officer_id)
        policy = RolePolicyRegistry.get(officer.role_id)
        dept = self._repo.get_department(officer.department_id)
        all_records = self.list_records(sort_by_urgency=True)
        all_tasks = self._repo.list_tasks()

        my_assigned = [r for r in all_records if r.assigned_officer_id == officer.person_id]
        if officer.role_id == "COMMISSIONER":
            dept_records = all_records
            dept_tasks = all_tasks
        else:
            dept_records = [r for r in all_records if r.department_id == officer.department_id]
            dept_tasks = [
                t
                for t in all_tasks
                if t.to_department_id == officer.department_id
                or t.from_department_id == officer.department_id
                or t.assigned_officer_id == officer.person_id
            ]

        my_open = [r for r in my_assigned if not r.is_closed()]
        dept_open = [r for r in dept_records if not r.is_closed()]
        pending_tasks = [t for t in dept_tasks if t.status != "COMPLETED"]
        overdue = [r for r in dept_open if r.get_sla_status()["state"] == "OVERDUE"]

        return {
            "officer": officer.to_dict(),
            "policy": policy.to_dict(),
            "department": dept.to_dict() if dept else {"department_id": officer.department_id, "name": officer.department_id, "code": "UNIT"},
            "stats": {
                "my_assigned_open": len(my_open),
                "my_assigned_total": len(my_assigned),
                "dept_open_records": len(dept_open),
                "dept_pending_tasks": len(pending_tasks),
                "overdue_in_scope": len(overdue),
            },
            "my_assigned_records": [r.to_dict() for r in my_assigned],
            "department_records": [r.to_dict() for r in dept_records],
            "department_tasks": [t.to_dict() for t in dept_tasks],
        }

    def list_roles(self) -> list[dict[str, Any]]:
        return RolePolicyRegistry.list_policies()

    # ---- Departments & Officers ----

    def list_departments(self) -> list[Department]:
        return self._repo.list_departments()

    def create_department(self, payload: dict[str, Any]) -> Department:
        dept = Department(
            department_id=payload.get("department_id", ""),
            name=payload.get("name", ""),
            code=payload.get("code", ""),
            head_title=payload.get("head_title", "Unit Commander"),
            contact_ext=payload.get("contact_ext", ""),
            description=payload.get("description", ""),
        )
        self._repo.save_department(dept)
        return dept

    def list_officers(self, department_id: str | None = None) -> list[Officer]:
        return self._repo.list_officers(department_id=department_id)

    def create_officer(self, payload: dict[str, Any]) -> Officer:
        dept_id = (payload.get("department_id") or "").strip().upper()
        self._require_department(dept_id)
        officer = Officer(
            full_name=payload.get("full_name", ""),
            badge_number=payload.get("badge_number", ""),
            rank=payload.get("rank", "Inspector"),
            department_id=dept_id,
            specialization=payload.get("specialization", "General Duty"),
            phone=payload.get("phone", ""),
            email=payload.get("email", ""),
            role_id=payload.get("role_id") or None,
            password=payload.get("password") or "officer123",
        )
        self._repo.save_officer(officer)
        return officer

    # ---- Cross-Registry Smart Matcher ----

    def find_registry_matches(self, record: TrackableRecord) -> list[MatchHit]:
        corpus = self._repo.list_records()
        return self._matcher.find_matches(record, corpus)

    def _run_and_apply_auto_match(self, record: TrackableRecord, actor: str) -> list[MatchHit]:
        hits = self.find_registry_matches(record)
        if not hits:
            return hits
        if isinstance(record, VerificationRequest) and not record.criminal_record_hit:
            record.update_checks(criminal_record_hit=True, actor="AutoMatcher")
            self._repo.save_record(record)
        for hit in hits:
            self._event_bus.publish(
                DomainEvent(
                    event_type="CRIMINAL_HIT_FLAGGED",
                    record_id=record.record_id,
                    department_id=record.department_id,
                    message=f"[Auto-Match] {hit.summary}",
                    actor=actor,
                )
            )
        return hits

    # ---- Records (Crime Cases & Verifications) ----

    def create_record(
        self,
        payload: dict[str, Any],
        actor: str = "Dispatch Desk",
        role_id: str = "COMMISSIONER",
        officer_dept_id: str | None = None,
    ) -> TrackableRecord:
        policy = RolePolicyRegistry.get(role_id)
        record = RecordFactory.create_record(payload)
        effective_dept = officer_dept_id if officer_dept_id is not None else record.department_id
        policy.assert_can_create_record(record.record_category(), record.department_id, effective_dept)

        self._require_department(record.department_id)
        if record.assigned_officer_id:
            self._require_officer(record.assigned_officer_id)
        record.add_timeline_event(actor, "RECORD_CREATED", f"Created as {record.__class__.__name__}")
        self._repo.save_record(record)

        self._event_bus.publish(
            DomainEvent(
                event_type="RECORD_CREATED",
                record_id=record.record_id,
                department_id=record.department_id,
                message=f"New {record.record_category()} logged: {record.title}",
                actor=actor,
            )
        )
        if record.priority == "CRITICAL" or record.calculate_urgency_score() >= 85:
            self._event_bus.publish(
                DomainEvent(
                    event_type="CRITICAL_RECORD_CREATED",
                    record_id=record.record_id,
                    department_id=record.department_id,
                    message=f"High-urgency ({record.calculate_urgency_score()}/100): {record.title}",
                    actor=actor,
                )
            )
        self._run_and_apply_auto_match(record, actor="AutoMatcher")
        return self._require_record(record.record_id)

    def list_records(
        self,
        category: str | None = None,
        department_id: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        search: str | None = None,
        sort_by_urgency: bool = True,
    ) -> list[TrackableRecord]:
        records = self._repo.list_records()
        if category:
            cat = category.strip().upper()
            records = [r for r in records if r.record_category() == cat]
        if department_id:
            dept = department_id.strip().upper()
            records = [r for r in records if r.department_id == dept]
        if status:
            st = status.strip().upper()
            records = [r for r in records if r.status == st]
        if priority:
            pr = priority.strip().upper()
            records = [r for r in records if r.priority == pr]
        if search:
            q = search.strip().lower()
            records = [
                r
                for r in records
                if q in r.record_id.lower()
                or q in r.title.lower()
                or q in r.description.lower()
                or q in r.location.lower()
                or (isinstance(r, CrimeCase) and (q in r.fir_number.lower() or q in r.complainant_name.lower()))
                or (
                    isinstance(r, VerificationRequest)
                    and (q in r.applicant_name.lower() or q in r.applicant_id_number.lower())
                )
            ]
        if sort_by_urgency:
            records = sorted(records, reverse=True)
        return records

    def get_record_detail(self, record_id: str) -> dict[str, Any]:
        record = self._require_record(record_id)
        data = record.to_dict()
        data["inter_department_tasks"] = [t.to_dict() for t in self._repo.list_tasks(record_id=record_id)]
        data["registry_matches"] = [m.to_dict() for m in self.find_registry_matches(record)]
        data["oop_metadata"] = record.get_oop_metadata()
        return data

    def transition_record_status(
        self,
        record_id: str,
        target_status: str,
        actor: str = "Supervisor",
        note: str = "",
        role_id: str = "COMMISSIONER",
        officer_id: str = "",
        officer_dept_id: str | None = None,
    ) -> TrackableRecord:
        policy = RolePolicyRegistry.get(role_id)
        record = self._require_record(record_id)
        effective_dept = officer_dept_id if officer_dept_id is not None else record.department_id
        policy.assert_can_transition_record(record, target_status, officer_id, effective_dept)
        record.transition_status(target_status, actor=actor, note=note)
        self._repo.save_record(record)
        self._event_bus.publish(
            DomainEvent(
                event_type="STATUS_UPDATED",
                record_id=record.record_id,
                department_id=record.department_id,
                message=f"Status updated to {record.status}",
                actor=actor,
            )
        )
        return record

    def assign_officer(self, record_id: str, officer_id: str, actor: str = "Supervisor") -> TrackableRecord:
        record = self._require_record(record_id)
        officer = self._require_officer(officer_id)
        record.assign_officer(officer.person_id, actor=actor)
        self._repo.save_record(record)
        self._event_bus.publish(
            DomainEvent(
                event_type="OFFICER_ASSIGNED",
                record_id=record.record_id,
                department_id=record.department_id,
                message=f"Assigned to {officer.rank} {officer.full_name}",
                actor=actor,
            )
        )
        return record

    def transfer_record_department(
        self,
        record_id: str,
        target_department_id: str,
        reason: str,
        actor: str = "Command",
        role_id: str = "COMMISSIONER",
    ) -> TrackableRecord:
        policy = RolePolicyRegistry.get(role_id)
        policy.assert_can_transfer_department()
        record = self._require_record(record_id)
        dept = self._require_department(target_department_id)
        record.transfer_department(dept.department_id, reason=reason, actor=actor)
        self._repo.save_record(record)
        self._event_bus.publish(
            DomainEvent(
                event_type="INTER_DEPT_ESCALATION",
                record_id=record.record_id,
                department_id=dept.department_id,
                message=f"Transferred to {dept.name}: {reason}",
                actor=actor,
            )
        )
        return record

    def add_record_note(self, record_id: str, actor: str, note: str) -> TrackableRecord:
        if not note or not note.strip():
            raise ValidationError("Investigation note cannot be empty.")
        record = self._require_record(record_id)
        record.add_timeline_event(actor, "CASE_NOTE", note)
        self._repo.save_record(record)
        return record

    def add_suspect_to_case(
        self,
        record_id: str,
        name: str,
        alias: str = "",
        status: str = "AT_LARGE",
        role_id: str = "COMMISSIONER",
    ) -> CrimeCase:
        policy = RolePolicyRegistry.get(role_id)
        policy.assert_can_manage_evidence()
        record = self._require_record(record_id)
        if not isinstance(record, CrimeCase):
            raise ValidationError("Suspects can only be linked to Crime Cases.")
        record.add_suspect(name=name, alias=alias, status=status)
        self._repo.save_record(record)
        self._run_and_apply_auto_match(record, actor="AutoMatcher")
        return record

    def update_verification_checks(
        self,
        record_id: str,
        identity_verified: bool | None = None,
        address_verified: bool | None = None,
        criminal_record_hit: bool | None = None,
        actor: str = "Verification Officer",
        role_id: str = "COMMISSIONER",
    ) -> VerificationRequest:
        policy = RolePolicyRegistry.get(role_id)
        policy.assert_can_screen_verification()
        record = self._require_record(record_id)
        if not isinstance(record, VerificationRequest):
            raise ValidationError("Background checks apply only to Police Verification requests.")
        record.update_checks(
            identity_verified=identity_verified,
            address_verified=address_verified,
            criminal_record_hit=criminal_record_hit,
            actor=actor,
        )
        self._repo.save_record(record)
        if record.criminal_record_hit:
            self._event_bus.publish(
                DomainEvent(
                    event_type="CRIMINAL_HIT_FLAGGED",
                    record_id=record.record_id,
                    department_id=record.department_id,
                    message=f"Criminal registry match flagged for applicant {record.applicant_name}",
                    actor=actor,
                )
            )
        return record

    # ---- Evidence Management & Hash Verification ----

    def add_evidence(
        self,
        record_id: str,
        label: str,
        evidence_type: str,
        collected_by: str,
        storage_location: str = "Central Evidence Locker",
        notes: str = "",
        role_id: str = "COMMISSIONER",
    ) -> EvidenceItem:
        policy = RolePolicyRegistry.get(role_id)
        policy.assert_can_manage_evidence()
        record = self._require_record(record_id)
        if not isinstance(record, CrimeCase):
            raise ValidationError("Evidence items can only be attached to Crime Cases.")
        item = EvidenceItem(
            record_id=record.record_id,
            label=label,
            evidence_type=evidence_type,
            collected_by=collected_by,
            storage_location=storage_location,
            notes=notes,
        )
        self._repo.save_evidence(item)
        record.attach_evidence(item)
        self._repo.save_record(record)
        self._event_bus.publish(
            DomainEvent(
                event_type="EVIDENCE_LOGGED",
                record_id=record.record_id,
                department_id=record.department_id,
                message=f"Evidence {item.evidence_id} ({item.label}) logged [SHA256:{item.head_hash[:10]}]",
                actor=collected_by,
            )
        )
        return item

    def transfer_evidence_custody(
        self,
        evidence_id: str,
        new_handler: str,
        new_location: str,
        new_status: str,
        remarks: str = "",
        role_id: str = "COMMISSIONER",
    ) -> EvidenceItem:
        policy = RolePolicyRegistry.get(role_id)
        policy.assert_can_manage_evidence()
        item = self._repo.get_evidence(evidence_id)
        if not item:
            raise RecordNotFoundError("Evidence", evidence_id)
        item.transfer_custody(
            new_handler=new_handler,
            new_location=new_location,
            new_status=new_status,
            remarks=remarks,
        )
        self._repo.save_evidence(item)
        return item

    def verify_evidence_custody(self, evidence_id: str) -> dict[str, Any]:
        item = self._repo.get_evidence(evidence_id)
        if not item:
            raise RecordNotFoundError("Evidence", evidence_id)
        return item.verify_custody_integrity()

    def verify_audit_chain(self) -> dict[str, Any]:
        return self._repo.verify_audit_chain()

    # ---- Inter-Department Coordination Tasks ----

    def create_inter_department_task(self, payload: dict[str, Any], actor: str = "Case Officer") -> InterDepartmentTask:
        record = self._require_record(payload.get("record_id", ""))
        from_dept = (payload.get("from_department_id") or record.department_id).strip().upper()
        to_dept = (payload.get("to_department_id") or "").strip().upper()
        self._require_department(from_dept)
        self._require_department(to_dept)
        task = InterDepartmentTask(
            record_id=record.record_id,
            from_department_id=from_dept,
            to_department_id=to_dept,
            title=payload.get("title", ""),
            instructions=payload.get("instructions", ""),
            priority=payload.get("priority", record.priority),
            assigned_officer_id=payload.get("assigned_officer_id"),
        )
        task.add_timeline_event(actor, "TASK_DISPATCHED", f"Requested assistance from {to_dept}")
        self._repo.save_task(task)
        record.add_timeline_event(actor, "INTER_DEPT_TASK", f"Sent {task.task_id} to {to_dept}: {task.title}")
        self._repo.save_record(record)
        self._event_bus.publish(
            DomainEvent(
                event_type="INTER_DEPT_TASK_CREATED",
                record_id=record.record_id,
                department_id=to_dept,
                message=f"{from_dept} -> {to_dept}: {task.title}",
                actor=actor,
            )
        )
        return task

    def list_tasks(
        self, record_id: str | None = None, department_id: str | None = None
    ) -> list[InterDepartmentTask]:
        return self._repo.list_tasks(record_id=record_id, department_id=department_id)

    def advance_task(
        self,
        task_id: str,
        target_status: str,
        resolution_note: str = "",
        actor: str = "Unit Officer",
        role_id: str = "COMMISSIONER",
        officer_dept_id: str | None = None,
    ) -> InterDepartmentTask:
        policy = RolePolicyRegistry.get(role_id)
        task = self._repo.get_task(task_id)
        if not task:
            raise RecordNotFoundError("InterDepartmentTask", task_id)
        effective_dept = officer_dept_id if officer_dept_id is not None else task.to_department_id
        policy.assert_can_advance_task(task, effective_dept)
        task.advance_status(target_status=target_status, resolution_note=resolution_note, actor=actor)
        self._repo.save_task(task)
        self._event_bus.publish(
            DomainEvent(
                event_type="INTER_DEPT_TASK_UPDATED",
                record_id=task.record_id,
                department_id=task.to_department_id,
                message=f"Task {task.task_id} marked {task.status}",
                actor=actor,
            )
        )
        return task

    # ---- Official Document Rendering (Template Method) ----

    def render_official_document(self, record_id: str) -> str:
        record = self._require_record(record_id)
        dept = self._repo.get_department(record.department_id)
        dept_name = dept.name if dept else record.department_id
        officer = self._repo.get_officer(record.assigned_officer_id) if record.assigned_officer_id else None
        officer_name = f"{officer.rank} {officer.full_name} ({officer.badge_number})" if officer else "Duty Command Officer"
        tasks = [t.to_dict() for t in self._repo.list_tasks(record_id=record_id)]
        return DocumentRendererFactory.render(record, department_name=dept_name, officer_name=officer_name, tasks=tasks)

    # ---- Presentation Simulator & OOP Inspector ----

    def simulate_live_incident(self) -> dict[str, Any]:
        """Creates a coordinated live multi-department incident to demonstrate all OOP patterns at once."""
        tag = uuid.uuid4().hex[:4].upper()
        crime = self.create_record(
            {
                "category": "CRIME_CASE",
                "crime_type": "CYBER_FRAUD",
                "title": f"Simulated Crypto & SIM-Hijack Syndicate #{tag}",
                "description": "High-speed corporate account takeover linked to cloned SIM cards.",
                "department_id": "DEPT-CYBER",
                "priority": "CRITICAL",
                "assigned_officer_id": "OFF-002",
                "location": "Financial District Node 4",
                "complainant_name": "Meridian FinTech Corp",
                "complainant_contact": "+91-99001-12345",
                "digital_artifacts": f"Wallet 0x{tag}99F, SIM ICCID-8991",
                "financial_loss": 125000.0,
                "suspects": [{"name": "Ananya Kulkarni", "alias": f"Shadow-{tag}", "status": "AT_LARGE"}],
            },
            actor="Incident Simulator",
        )
        ev = self.add_evidence(
            record_id=crime.record_id,
            label=f"Telecom Tower Dump & SIM Clone Log #{tag}",
            evidence_type="DIGITAL",
            collected_by="SI Meera Nair",
            storage_location="Cyber Vault Node B",
            notes="Captured live during simulation.",
        )
        task = self.create_inter_department_task(
            {
                "record_id": crime.record_id,
                "from_department_id": "DEPT-CYBER",
                "to_department_id": "DEPT-FORENSIC",
                "title": f"Analyze Cloned SIM Image #{tag}",
                "instructions": "Verify IMEI/IMSI fingerprints and cross-check central suspect registry.",
                "priority": "CRITICAL",
                "assigned_officer_id": "OFF-004",
            },
            actor="SI Meera Nair",
        )
        matches = self.find_registry_matches(crime)
        return {
            "record": crime.to_dict(),
            "evidence": ev.to_dict(),
            "task": task.to_dict(),
            "auto_matches": [m.to_dict() for m in matches],
        }

    # ---- Analytics, Audit & Reporting ----

    def get_dashboard_overview(self) -> dict[str, Any]:
        records = self._repo.list_records()
        departments = self._repo.list_departments()
        officers = self._repo.list_officers()
        tasks = self._repo.list_tasks()

        crime_cases = [r for r in records if r.record_category() == "CRIME_CASE"]
        verifications = [r for r in records if r.record_category() == "POLICE_VERIFICATION"]

        open_crimes = [r for r in crime_cases if not r.is_closed()]
        pending_verifs = [r for r in verifications if not r.is_closed()]
        flagged_verifs = [v for v in verifications if isinstance(v, VerificationRequest) and v.criminal_record_hit]
        critical_records = [r for r in records if not r.is_closed() and r.calculate_urgency_score() >= 80]
        pending_tasks = [t for t in tasks if t.status != "COMPLETED"]

        dept_stats = []
        for dept in departments:
            dept_records = [r for r in records if r.department_id == dept.department_id]
            dept_open = [r for r in dept_records if not r.is_closed()]
            incoming_tasks = [t for t in tasks if t.to_department_id == dept.department_id and t.status != "COMPLETED"]
            dept_stats.append(
                {
                    "department_id": dept.department_id,
                    "name": dept.name,
                    "code": dept.code,
                    "total_records": len(dept_records),
                    "open_records": len(dept_open),
                    "incoming_tasks": len(incoming_tasks),
                    "officer_count": len([o for o in officers if o.department_id == dept.department_id]),
                }
            )

        status_breakdown: dict[str, int] = {}
        subclass_breakdown: dict[str, int] = {}
        sla_summary = {"ON_TRACK": 0, "AT_RISK": 0, "OVERDUE": 0, "COMPLETED": 0}
        for rec in records:
            status_breakdown[rec.status] = status_breakdown.get(rec.status, 0) + 1
            cls_name = rec.__class__.__name__
            subclass_breakdown[cls_name] = subclass_breakdown.get(cls_name, 0) + 1
            sla_state = rec.get_sla_status()["state"]
            sla_summary[sla_state] = sla_summary.get(sla_state, 0) + 1

        return {
            "kpis": {
                "total_records": len(records),
                "open_crime_cases": len(open_crimes),
                "solved_crime_cases": len([r for r in crime_cases if r.status == "CLOSED_SOLVED"]),
                "pending_verifications": len(pending_verifs),
                "approved_verifications": len([r for r in verifications if r.status == "APPROVED"]),
                "flagged_verifications": len(flagged_verifs),
                "high_urgency_queue": len(critical_records),
                "pending_inter_dept_tasks": len(pending_tasks),
                "active_officers": len([o for o in officers if o.active]),
            },
            "department_workload": dept_stats,
            "status_breakdown": status_breakdown,
            "subclass_breakdown": subclass_breakdown,
            "sla_summary": sla_summary,
            "roles": self.list_roles(),
            "alerts": self._alert_observer.alerts[:10],
            "recent_audit_logs": self._repo.list_audit_logs(limit=25),
            "audit_integrity": self._repo.verify_audit_chain(),
        }

    def export_records(self, fmt: str, category: str | None = None, department_id: str | None = None) -> tuple[str, str, str]:
        exporter = self.EXPORTERS.get(fmt.strip().lower())
        if not exporter:
            raise ValidationError(f"Unsupported export format '{fmt}'. Choose from {list(self.EXPORTERS)}.")
        records = self.list_records(category=category, department_id=department_id)
        return exporter.export(records), exporter.content_type, exporter.file_extension

    # ---- Realistic Demo Seeder ----

    def seed_sample_data(self) -> None:
        departments = [
            Department("DEPT-CMD", "Central Command Headquarters", "HQ", "Police Commissioner", "Ext-001",
                       "Unified executive command overseeing all policing and verification departments."),
            Department("DEPT-CRIME", "Crime Investigation Branch", "CIB", "Deputy Commissioner (Crime)", "Ext-101",
                       "Handles major felonies, robbery, assault, and street crime investigations."),
            Department("DEPT-CYBER", "Cyber Crime & Digital Forensics", "CCDF", "Superintendent (Cyber)", "Ext-204",
                       "Investigates online financial fraud, phishing, and digital device forensics."),
            Department("DEPT-VERIF", "Police Verification & Clearance Unit", "PVCU", "Inspector In-Charge (Clearance)", "Ext-305",
                       "Processes passport, employment, tenant, and arms license background checks."),
            Department("DEPT-FORENSIC", "State Forensics & Ballistics Lab", "SFBL", "Chief Forensic Director", "Ext-410",
                       "Provides DNA, fingerprint, toxicology, and CCTV enhancement support."),
            Department("DEPT-MISSING", "Missing Persons & Special Victims", "MPSV", "Assistant Commissioner (Special)", "Ext-502",
                       "Coordinates amber alerts, missing citizens, and cross-jurisdiction tracing."),
        ]
        for d in departments:
            self._repo.save_department(d)

        officers = [
            Officer("Comm. Meera Deshpande", "CMD-0001", "Commissioner", "DEPT-CMD", "Unified Command", person_id="OFF-000", role_id="COMMISSIONER", password="command123"),
            Officer("Insp. Aarav Sharma", "POL-1042", "Inspector", "DEPT-CRIME", "Homicide & Robbery", person_id="OFF-001", role_id="INVESTIGATOR", password="officer123"),
            Officer("SI Meera Nair", "POL-2088", "Sub-Inspector", "DEPT-CYBER", "Financial Forensics", person_id="OFF-002", role_id="INVESTIGATOR", password="officer123"),
            Officer("Insp. Vikram Rathore", "POL-3115", "Inspector", "DEPT-VERIF", "Passport & Arms Clearance", person_id="OFF-003", role_id="VERIFICATION_OFFICER", password="officer123"),
            Officer("Dr. Kavita Rao", "LAB-4012", "Forensic Lead", "DEPT-FORENSIC", "DNA & Digital Imaging", person_id="OFF-004", role_id="FORENSICS", password="officer123"),
            Officer("SI Rohan Deshmukh", "POL-5091", "Sub-Inspector", "DEPT-MISSING", "Juvenile & Missing Persons", person_id="OFF-005", role_id="INVESTIGATOR", password="officer123"),
        ]
        for o in officers:
            self._repo.save_officer(o)

        sample_payloads = [
            {
                "record_id": "CRM-202601",
                "category": "CRIME_CASE",
                "record_type": "CyberCrimeCase",
                "title": "Coordinated UPI & Corporate Phishing Ring",
                "description": "Multiple victims reported unauthorized wire transfers routed through mule accounts.",
                "department_id": "DEPT-CYBER",
                "crime_type": "CYBER_FRAUD",
                "complainant_name": "Apex Logistics Pvt Ltd",
                "complainant_contact": "+91-98100-44512",
                "fir_number": "FIR-2026-0891",
                "priority": "CRITICAL",
                "status": "UNDER_INVESTIGATION",
                "assigned_officer_id": "OFF-002",
                "location": "Sector 18 Tech Park",
                "digital_artifacts": "IP 103.44.18.92, 4 mule bank accounts, phishing domain",
                "financial_loss": 85000.0,
            },
            {
                "record_id": "CRM-202602",
                "category": "CRIME_CASE",
                "record_type": "MissingPersonCase",
                "title": "Missing Minor — Last Seen Near Central Metro",
                "description": "14-year-old student failed to return home after evening coaching class.",
                "department_id": "DEPT-MISSING",
                "crime_type": "MISSING_PERSON",
                "complainant_name": "Sunita Verma",
                "complainant_contact": "+91-98221-11904",
                "fir_number": "FIR-2026-0904",
                "priority": "HIGH",
                "status": "UNDER_INVESTIGATION",
                "assigned_officer_id": "OFF-005",
                "location": "Central Metro Gate 3",
                "subject_age": 14,
                "last_seen_details": "Blue backpack, 17:45 hrs CCTV sighting",
            },
            {
                "record_id": "CRM-202603",
                "category": "CRIME_CASE",
                "record_type": "CrimeCase",
                "title": "Armored Jewelry Store Burglary",
                "description": "Night-time break-in bypassing perimeter alarm; vault lock tampered.",
                "department_id": "DEPT-CRIME",
                "crime_type": "BURGLARY",
                "complainant_name": "Kalyan Jewellers Hub",
                "complainant_contact": "+91-99301-77120",
                "fir_number": "FIR-2026-0845",
                "priority": "HIGH",
                "status": "FORENSICS_PENDING",
                "assigned_officer_id": "OFF-001",
                "location": "MG Road Commercial Market",
                "suspects": [{"name": "Unknown Masked Trio", "alias": "Red Van Gang", "status": "AT_LARGE"}],
            },
            {
                "record_id": "VER-202601",
                "category": "POLICE_VERIFICATION",
                "record_type": "PassportVerification",
                "title": "Passport Clearance — Ananya Kulkarni",
                "description": "Fresh international passport verification requested by Regional Passport Office.",
                "department_id": "DEPT-VERIF",
                "verification_type": "PASSPORT",
                "applicant_name": "Ananya Kulkarni",
                "applicant_id_number": "RPO-8841209",
                "applicant_phone": "+91-97654-32011",
                "priority": "MEDIUM",
                "status": "FIELD_VERIFICATION",
                "assigned_officer_id": "OFF-003",
                "location": "Indiranagar Block B",
                "identity_verified": True,
                "address_verified": False,
                "criminal_record_hit": False,
            },
            {
                "record_id": "VER-202602",
                "category": "POLICE_VERIFICATION",
                "record_type": "ArmsLicenseVerification",
                "title": "Arms License Renewal — Rajeev Malhotra",
                "description": "Renewal background & safe-storage audit for licensed firearm.",
                "department_id": "DEPT-VERIF",
                "verification_type": "ARMS_LICENSE",
                "applicant_name": "Rajeev Malhotra",
                "applicant_id_number": "ARM-449012",
                "applicant_phone": "+91-98111-60432",
                "priority": "HIGH",
                "status": "CRIMINAL_SCREENING",
                "assigned_officer_id": "OFF-003",
                "location": "Civil Lines Enclave",
                "identity_verified": True,
                "address_verified": True,
                "criminal_record_hit": True,
            },
            {
                "record_id": "VER-202603",
                "category": "POLICE_VERIFICATION",
                "record_type": "EmploymentVerification",
                "title": "Defense Contractor PCC — Siddharth Menon",
                "description": "Pre-employment police clearance certificate for aerospace facility access.",
                "department_id": "DEPT-VERIF",
                "verification_type": "EMPLOYMENT",
                "applicant_name": "Siddharth Menon",
                "applicant_id_number": "EMP-772301",
                "applicant_phone": "+91-98450-98211",
                "priority": "MEDIUM",
                "status": "APPROVED",
                "assigned_officer_id": "OFF-003",
                "location": "Whitefield Phase 2",
                "employer_name": "HAL Avionics Division",
                "identity_verified": True,
                "address_verified": True,
                "criminal_record_hit": False,
            },
        ]

        for payload in sample_payloads:
            self.create_record(payload, actor="System Seeder")

        self.add_evidence(
            record_id="CRM-202603",
            label="Latent Fingerprints on Vault Handle",
            evidence_type="FORENSIC_SAMPLE",
            collected_by="Insp. Aarav Sharma",
            storage_location="SFBL Bay 2",
            notes="Lifted from inner vault latch; awaiting AFIS match.",
        )
        self.add_evidence(
            record_id="CRM-202601",
            label="Bank Gateway Server Access Logs",
            evidence_type="DIGITAL",
            collected_by="SI Meera Nair",
            storage_location="Cyber Vault Drive #4",
            notes="SHA-256 verified export of suspicious login sessions.",
        )

        self.create_inter_department_task(
            {
                "record_id": "CRM-202603",
                "from_department_id": "DEPT-CRIME",
                "to_department_id": "DEPT-FORENSIC",
                "title": "Analyze Vault Fingerprints & Enhance Alley CCTV",
                "instructions": "Run AFIS comparison on lifted prints and enhance low-light plates from 02:15 hrs.",
                "priority": "HIGH",
                "assigned_officer_id": "OFF-004",
            },
            actor="Insp. Aarav Sharma",
        )
        self.create_inter_department_task(
            {
                "record_id": "VER-202602",
                "from_department_id": "DEPT-VERIF",
                "to_department_id": "DEPT-CRIME",
                "title": "Verify Pending 2022 Arms Act Dispute Match",
                "instructions": "Applicant flagged on regional court docket; confirm whether case is acquitted or active.",
                "priority": "HIGH",
                "assigned_officer_id": "OFF-001",
            },
            actor="Insp. Vikram Rathore",
        )
