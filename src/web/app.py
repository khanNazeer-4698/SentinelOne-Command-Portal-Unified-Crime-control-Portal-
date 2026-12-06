"""Flask web application & REST API for the Unified Police & Verification Dashboard."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template, request

from src.exceptions import DashboardError
from src.repositories.sqlite_repo import SQLiteRepository
from src.services.dashboard_service import CommandCenterService


def create_app(db_path: str | Path = "data/command_center.db", seed_demo: bool = True) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent / "templates"),
        static_folder=str(Path(__file__).parent / "static"),
    )

    repo = SQLiteRepository(db_path=db_path)
    service = CommandCenterService(repository=repo, seed_demo=seed_demo)
    app.config["COMMAND_SERVICE"] = service
    app.config["REPO"] = repo

    def active_role() -> str:
        return request.headers.get("X-Active-Role", "COMMISSIONER")

    @app.errorhandler(DashboardError)
    def handle_domain_error(err: DashboardError) -> tuple[Response, int]:
        if err.code == "NOT_FOUND":
            status_code = 404
        elif err.code == "DEPARTMENT_ACCESS_ERROR":
            status_code = 403
        else:
            status_code = 400
        return jsonify({"error": err.message, "code": err.code}), status_code

    @app.route("/")
    def index() -> str:
        return render_template("dashboard.html")

    @app.route("/records/<record_id>/document")
    def record_document(record_id: str) -> Response:
        html_doc = service.render_official_document(record_id)
        return Response(html_doc, mimetype="text/html")

    @app.route("/api/overview", methods=["GET"])
    def api_overview() -> Response:
        return jsonify(service.get_dashboard_overview())

    @app.route("/api/roles", methods=["GET"])
    def api_roles() -> Response:
        return jsonify(service.list_roles())

    @app.route("/api/departments", methods=["GET", "POST"])
    def api_departments() -> tuple[Response, int] | Response:
        if request.method == "GET":
            return jsonify([d.to_dict() for d in service.list_departments()])
        payload: dict[str, Any] = request.get_json(force=True) or {}
        dept = service.create_department(payload)
        return jsonify(dept.to_dict()), 201

    @app.route("/api/officers", methods=["GET", "POST"])
    def api_officers() -> tuple[Response, int] | Response:
        if request.method == "GET":
            dept_id = request.args.get("department_id")
            return jsonify([o.to_dict() for o in service.list_officers(department_id=dept_id)])
        payload = request.get_json(force=True) or {}
        officer = service.create_officer(payload)
        return jsonify(officer.to_dict()), 201

    @app.route("/api/records", methods=["GET", "POST"])
    def api_records() -> tuple[Response, int] | Response:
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
        actor = payload.get("actor", "Command Desk")
        record = service.create_record(payload, actor=actor, role_id=active_role())
        return jsonify(record.to_dict()), 201

    @app.route("/api/records/<record_id>", methods=["GET"])
    def api_record_detail(record_id: str) -> Response:
        return jsonify(service.get_record_detail(record_id))

    @app.route("/api/records/<record_id>/status", methods=["POST"])
    def api_record_status(record_id: str) -> Response:
        payload = request.get_json(force=True) or {}
        record = service.transition_record_status(
            record_id=record_id,
            target_status=payload.get("status", ""),
            actor=payload.get("actor", "Supervisor"),
            note=payload.get("note", ""),
            role_id=active_role(),
        )
        return jsonify(record.to_dict())

    @app.route("/api/records/<record_id>/assign", methods=["POST"])
    def api_record_assign(record_id: str) -> Response:
        payload = request.get_json(force=True) or {}
        record = service.assign_officer(
            record_id=record_id,
            officer_id=payload.get("officer_id", ""),
            actor=payload.get("actor", "Supervisor"),
        )
        return jsonify(record.to_dict())

    @app.route("/api/records/<record_id>/transfer", methods=["POST"])
    def api_record_transfer(record_id: str) -> Response:
        payload = request.get_json(force=True) or {}
        record = service.transfer_record_department(
            record_id=record_id,
            target_department_id=payload.get("department_id", ""),
            reason=payload.get("reason", "Department reassignment"),
            actor=payload.get("actor", "Command"),
            role_id=active_role(),
        )
        return jsonify(record.to_dict())

    @app.route("/api/records/<record_id>/notes", methods=["POST"])
    def api_record_note(record_id: str) -> Response:
        payload = request.get_json(force=True) or {}
        record = service.add_record_note(
            record_id=record_id,
            actor=payload.get("actor", "Officer"),
            note=payload.get("note", ""),
        )
        return jsonify(record.to_dict())

    @app.route("/api/records/<record_id>/suspects", methods=["POST"])
    def api_record_suspect(record_id: str) -> Response:
        payload = request.get_json(force=True) or {}
        case = service.add_suspect_to_case(
            record_id=record_id,
            name=payload.get("name", ""),
            alias=payload.get("alias", ""),
            status=payload.get("status", "AT_LARGE"),
            role_id=active_role(),
        )
        return jsonify(case.to_dict())

    @app.route("/api/records/<record_id>/checks", methods=["POST"])
    def api_verification_checks(record_id: str) -> Response:
        payload = request.get_json(force=True) or {}
        verif = service.update_verification_checks(
            record_id=record_id,
            identity_verified=payload.get("identity_verified"),
            address_verified=payload.get("address_verified"),
            criminal_record_hit=payload.get("criminal_record_hit"),
            actor=payload.get("actor", "Verification Officer"),
            role_id=active_role(),
        )
        return jsonify(verif.to_dict())

    @app.route("/api/records/<record_id>/evidence", methods=["POST"])
    def api_add_evidence(record_id: str) -> tuple[Response, int]:
        payload = request.get_json(force=True) or {}
        item = service.add_evidence(
            record_id=record_id,
            label=payload.get("label", ""),
            evidence_type=payload.get("evidence_type", "PHYSICAL"),
            collected_by=payload.get("collected_by", "Investigator"),
            storage_location=payload.get("storage_location", "Central Evidence Locker"),
            notes=payload.get("notes", ""),
            role_id=active_role(),
        )
        return jsonify(item.to_dict()), 201

    @app.route("/api/evidence/<evidence_id>/custody", methods=["POST"])
    def api_transfer_evidence(evidence_id: str) -> Response:
        payload = request.get_json(force=True) or {}
        item = service.transfer_evidence_custody(
            evidence_id=evidence_id,
            new_handler=payload.get("handler", ""),
            new_location=payload.get("location", ""),
            new_status=payload.get("status", "IN_TRANSIT"),
            remarks=payload.get("remarks", ""),
            role_id=active_role(),
        )
        return jsonify(item.to_dict())

    @app.route("/api/evidence/<evidence_id>/verify", methods=["GET"])
    def api_verify_evidence(evidence_id: str) -> Response:
        return jsonify(service.verify_evidence_custody(evidence_id))

    @app.route("/api/audit/verify", methods=["GET"])
    def api_verify_audit() -> Response:
        return jsonify(service.verify_audit_chain())

    @app.route("/api/simulate-incident", methods=["POST"])
    def api_simulate_incident() -> tuple[Response, int]:
        return jsonify(service.simulate_live_incident()), 201

    @app.route("/api/tasks", methods=["GET", "POST"])
    def api_tasks() -> tuple[Response, int] | Response:
        if request.method == "GET":
            tasks = service.list_tasks(
                record_id=request.args.get("record_id"),
                department_id=request.args.get("department_id"),
            )
            return jsonify([t.to_dict() for t in tasks])
        payload = request.get_json(force=True) or {}
        task = service.create_inter_department_task(payload, actor=payload.get("actor", "Case Officer"))
        return jsonify(task.to_dict()), 201

    @app.route("/api/tasks/<task_id>/status", methods=["POST"])
    def api_task_status(task_id: str) -> Response:
        payload = request.get_json(force=True) or {}
        task = service.advance_task(
            task_id=task_id,
            target_status=payload.get("status", ""),
            resolution_note=payload.get("resolution_note", ""),
            actor=payload.get("actor", "Unit Officer"),
            role_id=active_role(),
        )
        return jsonify(task.to_dict())

    @app.route("/api/export/<fmt>", methods=["GET"])
    def api_export(fmt: str) -> Response:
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
