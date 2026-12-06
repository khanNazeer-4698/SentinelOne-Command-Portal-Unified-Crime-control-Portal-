"""Unit & integration tests for OOP domain models, officer auth, workspaces, RBAC, and Flask API."""

from __future__ import annotations

import json
import unittest

from src.exceptions import (
    AuthenticationError,
    DepartmentAccessError,
    InvalidTransitionError,
    RecordNotFoundError,
    ValidationError,
)
from src.models.crime_case import CrimeCase, CyberCrimeCase, MissingPersonCase
from src.models.people import Citizen, Officer, Suspect
from src.models.verification import (
    ArmsLicenseVerification,
    EmploymentVerification,
    PassportVerification,
)
from src.patterns.exporter import CSVReportExporter, JSONReportExporter
from src.repositories.sqlite_repo import SQLiteRepository
from src.services.dashboard_service import CommandCenterService
from src.web.app import create_app


class TestOOPModels(unittest.TestCase):
    def test_person_polymorphism_and_officer_credentials(self) -> None:
        officer = Officer("Insp. Neha", "POL-901", "Inspector", "DEPT-CRIME", "Homicide", password="secret99")
        citizen = Citizen("Rahul Sen", national_id="ID-55", citizen_type="COMPLAINANT")
        suspect = Suspect("Vikram X", alias="Vicky", custody_status="AT_LARGE", risk_level="HIGH")

        self.assertEqual(officer.get_role(), "OFFICER")
        self.assertIn("POL-901", officer.get_role_summary())
        self.assertTrue(officer.verify_password("secret99"))
        self.assertFalse(officer.verify_password("wrong"))
        self.assertNotIn("password_hash", officer.to_dict())
        self.assertEqual(citizen.get_role(), "COMPLAINANT")
        self.assertIn("Vicky", suspect.get_role_summary())

        with self.assertRaises(ValidationError):
            Officer("A", "POL-1", "Rank", "DEPT-CRIME")

    def test_polymorphic_urgency_sla_and_oop_metadata(self) -> None:
        std = CrimeCase("Bike Theft", "Stolen near market", "DEPT-CRIME", priority="MEDIUM")
        cyber = CyberCrimeCase(
            "Wire Fraud", "Phishing transfer", "DEPT-CYBER", priority="MEDIUM", financial_loss=50000
        )
        missing = MissingPersonCase(
            "Missing Child", "Last seen at school gate", "DEPT-MISSING", priority="MEDIUM", subject_age=10
        )

        self.assertGreater(cyber.calculate_urgency_score(), std.calculate_urgency_score())
        self.assertGreaterEqual(missing.calculate_urgency_score(), 90)
        self.assertLess(cyber.get_sla_hours(), std.get_sla_hours())
        self.assertIn("Golden Hour", cyber.get_required_checklist()[0])
        self.assertEqual(cyber.get_sla_status()["sla_hours"], 36)
        self.assertIn("TrackableRecord", cyber.get_oop_metadata()["mro"])

    def test_state_machine_encapsulation(self) -> None:
        verif = PassportVerification(
            title="Passport Check",
            description="Routine check",
            department_id="DEPT-VERIF",
            applicant_name="Riya Das",
            applicant_id_number="RPO-1234",
        )
        self.assertEqual(verif.status, "SUBMITTED")
        with self.assertRaises(InvalidTransitionError):
            verif.transition_status("APPROVED")

        verif.transition_status("DOCUMENT_CHECK", actor="Clerk")
        verif.transition_status("FIELD_VERIFICATION", actor="SI")
        verif.transition_status("APPROVED", actor="Inspector")
        self.assertTrue(verif.is_closed())
        self.assertEqual(verif.get_sla_status()["state"], "COMPLETED")

    def test_arms_and_employment_subclasses(self) -> None:
        arms = ArmsLicenseVerification(
            title="Arms Renewal",
            description="Safe check",
            department_id="DEPT-VERIF",
            applicant_name="Karan",
            applicant_id_number="ARM-99",
        )
        emp = EmploymentVerification(
            title="Org PCC",
            description="Background check",
            department_id="DEPT-VERIF",
            applicant_name="Meena",
            applicant_id_number="EMP-10",
            employer_name="ISRO",
        )
        self.assertEqual(arms.priority, "HIGH")
        self.assertEqual(emp.to_dict()["employer_name"], "ISRO")


class TestServiceAndPatterns(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = SQLiteRepository(":memory:")
        self.service = CommandCenterService(self.repo, seed_demo=True)

    def tearDown(self) -> None:
        self.repo.close()

    def test_officer_authentication_and_separate_workspaces(self) -> None:
        with self.assertRaises(AuthenticationError):
            self.service.authenticate_officer("POL-1042", "wrongpass")

        crime_off = self.service.authenticate_officer("POL-1042", "officer123")
        verif_off = self.service.authenticate_officer("POL-3115", "officer123")
        forensic_off = self.service.authenticate_officer("LAB-4012", "officer123")

        ws_crime = self.service.get_officer_workspace(crime_off.person_id)
        ws_verif = self.service.get_officer_workspace(verif_off.person_id)
        ws_forensic = self.service.get_officer_workspace(forensic_off.person_id)

        self.assertTrue(all(r["department_id"] == "DEPT-CRIME" for r in ws_crime["department_records"]))
        self.assertTrue(all(r["department_id"] == "DEPT-VERIF" for r in ws_verif["department_records"]))
        self.assertGreaterEqual(len(ws_forensic["department_tasks"]), 1)

    def test_seeded_overview_and_priority_sorting(self) -> None:
        overview = self.service.get_dashboard_overview()
        self.assertGreaterEqual(overview["kpis"]["total_records"], 6)
        self.assertTrue(overview["audit_integrity"]["valid"])
        records = self.service.list_records(sort_by_urgency=True)
        scores = [r.calculate_urgency_score() for r in records]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_evidence_sha256_hash_chain_and_tamper_detection(self) -> None:
        case = self.service.create_record(
            {
                "category": "CRIME_CASE",
                "crime_type": "CYBER_FRAUD",
                "title": "Ransomware Attack",
                "description": "Hospital billing server encrypted.",
                "department_id": "DEPT-CYBER",
                "priority": "CRITICAL",
                "financial_loss": 25000,
            }
        )
        ev = self.service.add_evidence(
            record_id=case.record_id,
            label="Encrypted Disk Image",
            evidence_type="DIGITAL",
            collected_by="SI Meera",
        )
        self.service.transfer_evidence_custody(
            evidence_id=ev.evidence_id,
            new_handler="Dr. Kavita Rao",
            new_location="Forensic Lab Bay 1",
            new_status="IN_FORENSIC_LAB",
            remarks="Malware signature extraction",
        )
        integrity = self.service.verify_evidence_custody(ev.evidence_id)
        self.assertTrue(integrity["valid"])
        self.assertEqual(integrity["entries_checked"], 2)

        updated_ev = self.repo.get_evidence(ev.evidence_id)
        assert updated_ev is not None
        updated_ev._custody_log[0]["handler"] = "Tampered Actor"
        tampered_check = updated_ev.verify_custody_integrity()
        self.assertFalse(tampered_check["valid"])
        self.assertIn("tampering detected", tampered_check["reason"])

    def test_auto_cross_registry_matcher_flags_verification(self) -> None:
        self.service.add_suspect_to_case("CRM-202603", name="Rohan Mehta", alias="Rohan M")
        verif = self.service.create_record(
            {
                "category": "POLICE_VERIFICATION",
                "verification_type": "PASSPORT",
                "title": "Passport Check — Rohan Mehta",
                "description": "Applicant passport check",
                "department_id": "DEPT-VERIF",
                "applicant_name": "Rohan Mehta",
                "applicant_id_number": "RPO-5591",
            }
        )
        detail = self.service.get_record_detail(verif.record_id)
        self.assertTrue(detail["criminal_record_hit"])
        self.assertGreaterEqual(len(detail["registry_matches"]), 1)

    def test_rbac_policy_restrictions(self) -> None:
        with self.assertRaises(DepartmentAccessError):
            self.service.create_record(
                {
                    "category": "POLICE_VERIFICATION",
                    "verification_type": "TENANT",
                    "title": "Tenant Check",
                    "description": "Unauthorized role test",
                    "department_id": "DEPT-VERIF",
                    "applicant_name": "Test User",
                    "applicant_id_number": "TEN-01",
                },
                role_id="INVESTIGATOR",
            )

        with self.assertRaises(DepartmentAccessError):
            self.service.update_verification_checks("VER-202601", identity_verified=True, role_id="FORENSICS")

        with self.assertRaises(DepartmentAccessError):
            self.service.add_evidence("CRM-202601", "USB", "DIGITAL", "Officer", role_id="VERIFICATION_OFFICER")

    def test_document_templates_and_exporters(self) -> None:
        pcc_html = self.service.render_official_document("VER-202603")
        fir_html = self.service.render_official_document("CRM-202601")
        self.assertIn("Police Clearance Certificate", pcc_html)
        self.assertIn("First Information Report", fir_html)

        records = self.service.list_records()
        csv_text = CSVReportExporter().export(records)
        json_text = JSONReportExporter().export(records)
        self.assertIn("Record ID,Category,Type", csv_text)
        self.assertEqual(len(json.loads(json_text)), len(records))

    def test_missing_record_raises(self) -> None:
        with self.assertRaises(RecordNotFoundError):
            self.service.get_record_detail("CRM-DOESNOTEXIST")


class TestFlaskAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(db_path=":memory:", seed_demo=True)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.app.config["REPO"].close()

    def _login(self, badge: str, password: str) -> dict:
        res = self.client.post("/api/auth/login", json={"badge_number": badge, "password": password})
        self.assertEqual(res.status_code, 200)
        return res.get_json()

    def test_auth_required_and_per_officer_login_isolation(self) -> None:
        # Unauthenticated browser hits redirect to /login; API returns 401
        unauth_page = self.client.get("/")
        self.assertEqual(unauth_page.status_code, 302)
        self.assertIn("/login", unauth_page.headers["Location"])

        unauth_api = self.client.get("/api/overview")
        self.assertEqual(unauth_api.status_code, 401)

        login_page = self.client.get("/login")
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(b"SentinelOne Command Portal", login_page.data)
        self.assertNotIn(b"officer123", login_page.data)
        self.assertNotIn(b"command123", login_page.data)
        self.assertNotIn(b"POL-1042", login_page.data)

        # Login as Crime Branch Investigator (POL-1042)
        ws = self._login("POL-1042", "officer123")
        self.assertEqual(ws["officer"]["role_id"], "INVESTIGATOR")
        self.assertEqual(ws["workspace"]["department"]["department_id"], "DEPT-CRIME")

        # Investigator cannot approve/screen a Police Verification -> 403
        forbidden = self.client.post("/api/records/VER-202601/checks", json={"identity_verified": True})
        self.assertEqual(forbidden.status_code, 403)

        # Logout and login as Verification Officer (POL-3115) -> 200 allowed
        self.client.post("/api/auth/logout")
        self._login("POL-3115", "officer123")
        allowed = self.client.post("/api/records/VER-202601/checks", json={"address_verified": True})
        self.assertEqual(allowed.status_code, 200)
        self.assertTrue(allowed.get_json()["address_verified"])

    def test_commissioner_registers_new_officer_who_can_login(self) -> None:
        self._login("CMD-0001", "command123")

        create_off = self.client.post(
            "/api/officers",
            json={
                "full_name": "SI Priya Nair",
                "badge_number": "POL-8800",
                "rank": "Sub-Inspector",
                "department_id": "DEPT-CYBER",
                "role_id": "INVESTIGATOR",
                "password": "priya99",
                "specialization": "Malware Analysis",
            },
        )
        self.assertEqual(create_off.status_code, 201)

        self.client.post("/api/auth/logout")
        new_ws = self._login("POL-8800", "priya99")
        self.assertEqual(new_ws["officer"]["full_name"], "SI Priya Nair")
        self.assertEqual(new_ws["workspace"]["department"]["department_id"], "DEPT-CYBER")

    def test_simulator_documents_and_integrity_endpoints(self) -> None:
        self._login("CMD-0001", "command123")

        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn(b"SentinelOne", home.data)

        sim = self.client.post("/api/simulate-incident")
        self.assertEqual(sim.status_code, 201)
        sim_data = sim.get_json()
        self.assertGreaterEqual(len(sim_data["auto_matches"]), 1)

        doc_res = self.client.get(f"/records/{sim_data['record']['record_id']}/document")
        self.assertEqual(doc_res.status_code, 200)
        self.assertIn(b"First Information Report", doc_res.data)

        audit_res = self.client.get("/api/audit/verify")
        self.assertEqual(audit_res.status_code, 200)
        self.assertTrue(audit_res.get_json()["valid"])

        ev_res = self.client.get(f"/api/evidence/{sim_data['evidence']['evidence_id']}/verify")
        self.assertEqual(ev_res.status_code, 200)
        self.assertTrue(ev_res.get_json()["valid"])

        export_res = self.client.get("/api/export/csv")
        self.assertEqual(export_res.status_code, 200)
        self.assertIn("text/csv", export_res.content_type)


if __name__ == "__main__":
    unittest.main()
