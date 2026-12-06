"""Official Printable Document Generation using the Template Method Pattern."""

from __future__ import annotations

from abc import ABC, abstractmethod
import hashlib
import html
from typing import Any

from src.models.base import TrackableRecord, utc_now_iso
from src.models.crime_case import CrimeCase
from src.models.verification import VerificationRequest


class DocumentTemplate(ABC):
    """Abstract Template Method defining official police document layout & verification seal."""

    def render_html(
        self,
        record: TrackableRecord,
        department_name: str,
        officer_name: str,
        tasks: list[dict[str, Any]] | None = None,
    ) -> str:
        doc_title = self._document_title(record)
        doc_code = self._verification_code(record)
        body_html = self._render_body(record, tasks or [])
        footer_html = self._render_footer(record, officer_name)
        generated_at = utc_now_iso()

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{html.escape(doc_title)} — {html.escape(record.record_id)}</title>
  <style>
    body {{ font-family: "Georgia", "Times New Roman", serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 24px; }}
    .sheet {{ max-width: 820px; margin: 0 auto; background: #fff; border: 2px solid #0f172a; padding: 34px 40px; box-shadow: 0 12px 30px rgba(15,23,42,0.12); }}
    .toolbar {{ max-width: 820px; margin: 0 auto 14px; display: flex; justify-content: space-between; align-items: center; font-family: sans-serif; }}
    .print-btn {{ background: #1d4ed8; color: #fff; border: none; padding: 9px 18px; border-radius: 6px; cursor: pointer; font-weight: 600; }}
    .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 3px double #0f172a; padding-bottom: 16px; margin-bottom: 20px; }}
    .emblem {{ width: 64px; height: 64px; border: 2px solid #0f172a; border-radius: 50%; display: grid; place-items: center; font-weight: bold; font-size: 14px; text-align: center; background: #f8fafc; }}
    .doc-title {{ text-align: center; flex: 1; padding: 0 16px; }}
    .doc-title h1 {{ margin: 0; font-size: 20px; text-transform: uppercase; letter-spacing: 1px; }}
    .doc-title p {{ margin: 4px 0 0; font-size: 13px; color: #475569; }}
    .seal-box {{ text-align: right; font-family: monospace; font-size: 11px; border: 1px solid #94a3b8; padding: 6px 8px; background: #f8fafc; }}
    .meta-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px 20px; background: #f8fafc; border: 1px solid #cbd5e1; padding: 14px; margin-bottom: 18px; font-size: 14px; }}
    .section {{ margin-bottom: 18px; }}
    .section h3 {{ font-size: 14px; text-transform: uppercase; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; margin-bottom: 8px; letter-spacing: 0.5px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 7px 9px; text-align: left; }}
    th {{ background: #f1f5f9; }}
    .badge {{ display: inline-block; padding: 3px 10px; font-family: sans-serif; font-size: 11px; font-weight: 700; border-radius: 4px; }}
    .ok {{ background: #dcfce7; color: #166534; }}
    .warn {{ background: #fee2e2; color: #991b1b; }}
    .footer {{ margin-top: 28px; padding-top: 16px; border-top: 1px solid #94a3b8; display: flex; justify-content: space-between; font-size: 13px; }}
    .sig {{ text-align: right; }}
    @media print {{ body {{ background: #fff; padding: 0; }} .toolbar {{ display: none; }} .sheet {{ border: none; box-shadow: none; }} }}
  </style>
</head>
<body>
  <div class="toolbar">
    <span>SentinelOne Official Document Generator (Template Method Pattern)</span>
    <button class="print-btn" onclick="window.print()">Print / Save as PDF</button>
  </div>
  <div class="sheet">
    <div class="header">
      <div class="emblem">GOVT<br>POLICE</div>
      <div class="doc-title">
        <h1>{html.escape(doc_title)}</h1>
        <p>{html.escape(department_name)} • Unified Command Registry</p>
      </div>
      <div class="seal-box">
        <div>DOC REF: {html.escape(record.record_id)}</div>
        <div>VERIFY HASH:</div>
        <strong>{doc_code}</strong>
      </div>
    </div>
    {body_html}
    {footer_html}
    <div style="margin-top:16px;font-size:11px;color:#64748b;text-align:center;">
      Generated electronically by SentinelOne Command Center on {generated_at} • Tamper Verification Code: {doc_code}
    </div>
  </div>
</body>
</html>"""

    @staticmethod
    def _verification_code(record: TrackableRecord) -> str:
        digest = hashlib.sha256(f"{record.record_id}:{record.status}:{record.updated_at}".encode("utf-8")).hexdigest()
        return digest[:16].upper()

    @abstractmethod
    def _document_title(self, record: TrackableRecord) -> str: ...

    @abstractmethod
    def _render_body(self, record: TrackableRecord, tasks: list[dict[str, Any]]) -> str: ...

    @abstractmethod
    def _render_footer(self, record: TrackableRecord, officer_name: str) -> str: ...


class ClearanceCertificateTemplate(DocumentTemplate):
    """Generates official Police Clearance Certificate (PCC) / Verification Report."""

    def _document_title(self, record: TrackableRecord) -> str:
        if record.status == "APPROVED":
            return "Police Clearance Certificate (PCC)"
        return "Police Verification Screening Dossier"

    def _render_body(self, record: TrackableRecord, tasks: list[dict[str, Any]]) -> str:
        assert isinstance(record, VerificationRequest)
        status_cls = "ok" if record.status == "APPROVED" and not record.criminal_record_hit else "warn"
        verdict = (
            "NO ADVERSE CRIMINAL RECORD FOUND — CLEARED"
            if record.status == "APPROVED" and not record.criminal_record_hit
            else f"CURRENT STATUS: {record.status}"
        )
        return f"""
        <div class="meta-grid">
          <div><strong>Applicant Name:</strong> {html.escape(record.applicant_name)}</div>
          <div><strong>ID / Reference No:</strong> {html.escape(record.applicant_id_number)}</div>
          <div><strong>Verification Type:</strong> {html.escape(record.verification_type)}</div>
          <div><strong>Jurisdiction / Address:</strong> {html.escape(record.location or 'N/A')}</div>
          <div><strong>Identity Verified:</strong> {'YES' if record.identity_verified else 'PENDING'}</div>
          <div><strong>Address Verified:</strong> {'YES' if record.address_verified else 'PENDING'}</div>
          <div><strong>Criminal Registry Hit:</strong> {'FLAGGED' if record.criminal_record_hit else 'NONE'}</div>
          <div><strong>Verdict:</strong> <span class="badge {status_cls}">{html.escape(verdict)}</span></div>
        </div>
        <div class="section">
          <h3>Scope &amp; Certification Statement</h3>
          <p>{html.escape(record.description)}</p>
          <p>This record certifies the police background verification outcome based on identity validation, field jurisdiction inquiry, and central crime database screening as of {html.escape(record.updated_at)}.</p>
        </div>
        <div class="section">
          <h3>Verification Audit Trail</h3>
          <table>
            <thead><tr><th>Timestamp</th><th>Action</th><th>Actor</th><th>Details</th></tr></thead>
            <tbody>
              {''.join(f"<tr><td>{html.escape(e['timestamp'])}</td><td>{html.escape(e['action'])}</td><td>{html.escape(e['actor'])}</td><td>{html.escape(e['details'])}</td></tr>" for e in record.timeline)}
            </tbody>
          </table>
        </div>"""

    def _render_footer(self, record: TrackableRecord, officer_name: str) -> str:
        return f"""
        <div class="footer">
          <div>
            <strong>Issuing Unit:</strong><br>{html.escape(record.department_id)}<br>
            Valid for official government/employment reference.
          </div>
          <div class="sig">
            <strong>Authorized Signatory</strong><br><br>
            ___________________________<br>
            {html.escape(officer_name)}
          </div>
        </div>"""


class FIRDossierTemplate(DocumentTemplate):
    """Generates official FIR & Investigation Dossier including SHA-256 evidence chain."""

    def _document_title(self, record: TrackableRecord) -> str:
        return "First Information Report (FIR) & Case Dossier"

    def _render_body(self, record: TrackableRecord, tasks: list[dict[str, Any]]) -> str:
        assert isinstance(record, CrimeCase)
        ev_rows = "".join(
            f"<tr><td>{html.escape(e.evidence_id)}</td><td>{html.escape(e.label)}</td><td>{html.escape(e.evidence_type)}</td><td>{html.escape(e.status)}</td><td style='font-family:monospace;font-size:11px'>{e.head_hash[:16]}...</td></tr>"
            for e in record.evidence_items
        ) or "<tr><td colspan='5'>No physical or digital evidence cataloged.</td></tr>"

        suspect_rows = "".join(
            f"<li><strong>{html.escape(s['name'])}</strong> (Alias: {html.escape(s.get('alias') or 'N/A')}) — {html.escape(s['status'])}</li>"
            for s in record.suspects
        ) or "<li>No suspects formally linked yet.</li>"

        task_rows = "".join(
            f"<tr><td>{html.escape(t['task_id'])}</td><td>{html.escape(t['from_department_id'])} → {html.escape(t['to_department_id'])}</td><td>{html.escape(t['title'])}</td><td>{html.escape(t['status'])}</td></tr>"
            for t in tasks
        ) or "<tr><td colspan='4'>No inter-department support requests recorded.</td></tr>"

        return f"""
        <div class="meta-grid">
          <div><strong>FIR Number:</strong> {html.escape(record.fir_number)}</div>
          <div><strong>Case Class:</strong> {html.escape(record.__class__.__name__)}</div>
          <div><strong>Crime Category:</strong> {html.escape(record.crime_type)}</div>
          <div><strong>Current Status:</strong> {html.escape(record.status)}</div>
          <div><strong>Complainant:</strong> {html.escape(record.complainant_name)}</div>
          <div><strong>Location:</strong> {html.escape(record.location or 'N/A')}</div>
          <div><strong>Priority / Urgency:</strong> {html.escape(record.priority)} ({record.calculate_urgency_score()}/100)</div>
          <div><strong>Target SLA:</strong> {record.get_sla_hours()} Hours</div>
        </div>
        <div class="section">
          <h3>Incident Summary</h3>
          <p>{html.escape(record.description)}</p>
        </div>
        <div class="section">
          <h3>Linked Suspects</h3>
          <ul>{suspect_rows}</ul>
        </div>
        <div class="section">
          <h3>Cataloged Evidence &amp; SHA-256 Custody Head</h3>
          <table>
            <thead><tr><th>ID</th><th>Label</th><th>Type</th><th>Status</th><th>SHA-256 Head</th></tr></thead>
            <tbody>{ev_rows}</tbody>
          </table>
        </div>
        <div class="section">
          <h3>Inter-Department Coordination Tickets</h3>
          <table>
            <thead><tr><th>Task ID</th><th>Route</th><th>Title</th><th>Status</th></tr></thead>
            <tbody>{task_rows}</tbody>
          </table>
        </div>"""

    def _render_footer(self, record: TrackableRecord, officer_name: str) -> str:
        return f"""
        <div class="footer">
          <div>
            <strong>Lead Department:</strong><br>{html.escape(record.department_id)}<br>
            Confidential Law Enforcement Record
          </div>
          <div class="sig">
            <strong>Investigating Officer</strong><br><br>
            ___________________________<br>
            {html.escape(officer_name)}
          </div>
        </div>"""


class DocumentRendererFactory:
    """Selects the right DocumentTemplate subclass for any TrackableRecord."""

    @staticmethod
    def render(
        record: TrackableRecord,
        department_name: str,
        officer_name: str,
        tasks: list[dict[str, Any]] | None = None,
    ) -> str:
        if isinstance(record, VerificationRequest):
            return ClearanceCertificateTemplate().render_html(record, department_name, officer_name, tasks)
        return FIRDossierTemplate().render_html(record, department_name, officer_name, tasks)
