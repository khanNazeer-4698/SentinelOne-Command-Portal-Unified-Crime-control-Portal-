"""Flask web application & REST API with Officer Session Authentication and RBAC."""

from __future__ import annotations

import os
from pathlib import Path
import secrets
from typing import Any

from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for

from src.exceptions import AuthenticationError, DashboardError
from src.models.people import Officer
from src.repositories.sqlite_repo import SQLiteRepository
from src.services.dashboard_service import CommandCenterService


def create_app(db_path: str | Path = "data/command_center.db", seed_demo: bool = True) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent / "templates"),
        static_folder=str(Path(__file__).parent / "static"),
    )
    app.secret_key = os.environ.get("DASHBOARD_SECRET_KEY") or secrets.token_hex(32)

    repo = SQLiteRepository(db_path=db_path)
    service = CommandCenterService(repository=repo, seed_demo=seed_demo)
    app.config["COMMAND_SERVICE"] = service
    app.config["REPO"] = repo

    def get_authenticated_officer() -> Officer | None:
        officer_id = session.get("officer_id")
        if not officer_id:
            return None
        officer = service.get_officer_by_id(officer_id)
        if not officer or not officer.active:
            session.clear()
            return None
        return officer

    def require_api_officer() -> Officer:
        officer = get_authenticated_officer()
        if not officer:
            raise AuthenticationError("Authentication required. Please log in with your officer badge.")
        return officer

    @app.errorhandler(DashboardError)
    def handle_domain_error(err: DashboardError) -> tuple[Response, int]:
        if err.code == "NOT_FOUND":
            status_code = 404
        elif err.code == "DEPARTMENT_ACCESS_ERROR":
            status_code = 403
        elif err.code == "AUTHENTICATION_ERROR":
            status_code = 401
        else:
            status_code = 400
        return jsonify({"error": err.message, "code": err.code}), status_code

    # ---- Officer Authentication Pages & API ----

    @app.route("/login", methods=["GET", "POST"])
    def login_page() -> Any:
        if request.method == "GET":
            if get_authenticated_officer():
                return redirect(url_for("index"))
            return render_template("login.html", error=None)

        badge = (request.form.get("badge_number") or "").strip()
        password = request.form.get("password") or ""
        try:
            officer = service.authenticate_officer(badge, password)
            session["officer_id"] = officer.person_id
            return redirect(url_for("index"))
        except AuthenticationError as err:
            return render_template("login.html", error=err.message), 401

    @app.route("/logout", methods=["GET", "POST"])
    def logout() -> Any:
        session.clear()
        return redirect(url_for("login_page"))

    @app.route("/api/auth/login", methods=["POST"])
    def api_auth_login() -> Response:
        payload = request.get_json(force=True) or {}
        officer = service.authenticate_officer(
            badge_number=payload.get("badge_number", ""),
            password=payload.get("password", ""),
        )
        session["officer_id"] = officer.person_id
        return jsonify({"officer": officer.to_dict(), "workspace": service.get_officer_workspace(officer.person_id)})

    @app.route("/api/auth/logout", methods=["POST"])
    def api_auth_logout() -> Response:
        session.clear()
        return jsonify({"logged_out": True})

    @app.route("/api/auth/me", methods=["GET"])
    def api_auth_me() -> Response:
        officer = require_api_officer()
        return jsonify(officer.to_dict())

    @app.route("/api/my-workspace", methods=["GET"])
    def api_my_workspace() -> Response:
        officer = require_api_officer()
        return jsonify(service.get_officer_workspace(officer.person_id))

    # ---- Protected Dashboard & Document Routes ----

    @app.route("/")
    def index() -> Any:
        if not get_authenticated_officer():
            return redirect(url_for("login_page"))
        return render_template("dashboard.html")

    @app.route("/records/<record_id>/document")
    def record_document(record_id: str) -> Any:
        if not get_authenticated_officer():
            return redirect(url_for("login_page"))
        html_doc = service.render_official_document(record_id)
        return Response(html_doc, mimetype="text/html")

    @app.route("/api/overview", methods=["GET"])
    def api_overview() -> Response:
        require_api_officer()
        return jsonify(service.get_dashboard_overview())

    @app.route("/api/roles", methods=["GET"])
    def api_roles() -> Response:
        require_api_officer()
        return jsonify(service.list_roles())

    @app.route("/api/departments", methods=["GET", "POST"])
    def api_departments() -> tuple[Response, int] | Response:
        officer = require_api_officer()
        if request.method == "GET":
            return jsonify([d.to_dict() for d in service.list_departments()])
        if officer.role_id != "COMMISSIONER":
            return jsonify({"error": "Only Commissioner can register departments.", "code": "DEPARTMENT_ACCESS_ERROR"}), 403
        payload: dict[str, Any] = request.get_json(force=True) or {}
        dept = service.create_department(payload)
        return jsonify(dept.to_dict()), 201

    @app.route("/api/officers", methods=["GET", "POST"])
    def api_officers() -> tuple[Response, int] | Response:
        officer = require_api_officer()
        if request.method == "GET":
            dept_id = request.args.get("department_id")
            return jsonify([o.to_dict() for o in service.list_officers(department_id=dept_id)])
        if officer.role_id != "COMMISSIONER":
            return jsonify({"error": "Only Commissioner can register new officer accounts.", "code": "DEPARTMENT_ACCESS_ERROR"}), 403
        payload = request.get_json(force=True) or {}
        created = service.create_officer(payload)
        return jsonify(created.to_dict()), 201

    @app.route("/api/records", methods=["GET", "POST"])
    def api_records() -> tuple[Response, int] | Response:
        officer = require_api_officer()
        if request.method == "GET":
            records = service.list_records(
                category=request.args.get("category"),
                department_id=request.args.get("department_id"),
                status=request.args.get("status"),
                priority=request.args.get("priority"),
                search=request.args.get("search"),
            )
            return jsonify([r.to_dict() for r in records])
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        record = service.create_record(payload, actor=actor, role_id=officer.role_id, officer_dept_id=officer.department_id)
        return jsonify(record.to_dict()), 201

    @app.route("/api/records/<record_id>", methods=["GET"])
    def api_record_detail(record_id: str) -> Response:
        require_api_officer()
        return jsonify(service.get_record_detail(record_id))

    @app.route("/api/records/<record_id>/status", methods=["POST"])
    def api_record_status(record_id: str) -> Response:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        record = service.transition_record_status(
            record_id=record_id,
            target_status=payload.get("status", ""),
            actor=actor,
            note=payload.get("note", ""),
            role_id=officer.role_id,
            officer_id=officer.person_id,
            officer_dept_id=officer.department_id,
        )
        return jsonify(record.to_dict())

    @app.route("/api/records/<record_id>/assign", methods=["POST"])
    def api_record_assign(record_id: str) -> Response:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        record = service.assign_officer(
            record_id=record_id,
            officer_id=payload.get("officer_id", ""),
            actor=actor,
        )
        return jsonify(record.to_dict())

    @app.route("/api/records/<record_id>/transfer", methods=["POST"])
    def api_record_transfer(record_id: str) -> Response:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        record = service.transfer_record_department(
            record_id=record_id,
            target_department_id=payload.get("department_id", ""),
            reason=payload.get("reason", "Department reassignment"),
            actor=actor,
            role_id=officer.role_id,
        )
        return jsonify(record.to_dict())

    @app.route("/api/records/<record_id>/notes", methods=["POST"])
    def api_record_note(record_id: str) -> Response:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        record = service.add_record_note(
            record_id=record_id,
            actor=actor,
            note=payload.get("note", ""),
        )
        return jsonify(record.to_dict())

    @app.route("/api/records/<record_id>/suspects", methods=["POST"])
    def api_record_suspect(record_id: str) -> Response:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        case = service.add_suspect_to_case(
            record_id=record_id,
            name=payload.get("name", ""),
            alias=payload.get("alias", ""),
            status=payload.get("status", "AT_LARGE"),
            role_id=officer.role_id,
        )
        return jsonify(case.to_dict())

    @app.route("/api/records/<record_id>/checks", methods=["POST"])
    def api_verification_checks(record_id: str) -> Response:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        verif = service.update_verification_checks(
            record_id=record_id,
            identity_verified=payload.get("identity_verified"),
            address_verified=payload.get("address_verified"),
            criminal_record_hit=payload.get("criminal_record_hit"),
            actor=actor,
            role_id=officer.role_id,
        )
        return jsonify(verif.to_dict())

    @app.route("/api/records/<record_id>/evidence", methods=["POST"])
    def api_add_evidence(record_id: str) -> tuple[Response, int]:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        item = service.add_evidence(
            record_id=record_id,
            label=payload.get("label", ""),
            evidence_type=payload.get("evidence_type", "PHYSICAL"),
            collected_by=actor,
            storage_location=payload.get("storage_location", "Central Evidence Locker"),
            notes=payload.get("notes", ""),
            role_id=officer.role_id,
        )
        return jsonify(item.to_dict()), 201

    @app.route("/api/evidence/<evidence_id>/custody", methods=["POST"])
    def api_transfer_evidence(evidence_id: str) -> Response:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        item = service.transfer_evidence_custody(
            evidence_id=evidence_id,
            new_handler=payload.get("handler", actor),
            new_location=payload.get("location", ""),
            new_status=payload.get("status", "IN_TRANSIT"),
            remarks=payload.get("remarks", ""),
            role_id=officer.role_id,
        )
        return jsonify(item.to_dict())

    @app.route("/api/evidence/<evidence_id>/verify", methods=["GET"])
    def api_verify_evidence(evidence_id: str) -> Response:
        require_api_officer()
        return jsonify(service.verify_evidence_custody(evidence_id))

    @app.route("/api/audit/verify", methods=["GET"])
    def api_verify_audit() -> Response:
        require_api_officer()
        return jsonify(service.verify_audit_chain())

    @app.route("/api/simulate-incident", methods=["POST"])
    def api_simulate_incident() -> tuple[Response, int]:
        require_api_officer()
        return jsonify(service.simulate_live_incident()), 201

    @app.route("/api/tasks", methods=["GET", "POST"])
    def api_tasks() -> tuple[Response, int] | Response:
        officer = require_api_officer()
        if request.method == "GET":
            tasks = service.list_tasks(
                record_id=request.args.get("record_id"),
                department_id=request.args.get("department_id"),
            )
            return jsonify([t.to_dict() for t in tasks])
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        task = service.create_inter_department_task(payload, actor=actor)
        return jsonify(task.to_dict()), 201

    @app.route("/api/tasks/<task_id>/status", methods=["POST"])
    def api_task_status(task_id: str) -> Response:
        officer = require_api_officer()
        payload = request.get_json(force=True) or {}
        actor = f"{officer.full_name} ({officer.badge_number})"
        task = service.advance_task(
            task_id=task_id,
            target_status=payload.get("status", ""),
            resolution_note=payload.get("resolution_note", ""),
            actor=actor,
            role_id=officer.role_id,
            officer_dept_id=officer.department_id,
        )
        return jsonify(task.to_dict())

    @app.route("/api/export/<fmt>", methods=["GET"])
    def api_export(fmt: str) -> Response:
        require_api_officer()
        content, mime, ext = service.export_records(
            fmt=fmt,
            category=request.args.get("category"),
            department_id=request.args.get("department_id"),
        )
        return Response(
            content,
            mimetype=mime,
            headers={"Content-Disposition": f"attachment; filename=command_report.{ext}"},
        )

    return app
