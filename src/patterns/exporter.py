"""Strategy pattern for exporting dashboard records in multiple formats."""

from __future__ import annotations

from abc import ABC, abstractmethod
import csv
import io
import json
from typing import Sequence

from src.models.base import TrackableRecord


class ReportExporter(ABC):
    """Abstract Strategy interface for record report exporters."""

    @property
    @abstractmethod
    def content_type(self) -> str:
        """MIME type for HTTP download."""

    @property
    @abstractmethod
    def file_extension(self) -> str:
        """File extension for exported report."""

    @abstractmethod
    def export(self, records: Sequence[TrackableRecord]) -> str:
        """Serialize a sequence of TrackableRecord instances."""


class JSONReportExporter(ReportExporter):
    """Exports records as formatted JSON."""

    @property
    def content_type(self) -> str:
        return "application/json"

    @property
    def file_extension(self) -> str:
        return "json"

    def export(self, records: Sequence[TrackableRecord]) -> str:
        return json.dumps([record.to_dict() for record in records], indent=2)


class CSVReportExporter(ReportExporter):
    """Exports records as tabular CSV for spreadsheet/department reporting."""

    @property
    def content_type(self) -> str:
        return "text/csv"

    @property
    def file_extension(self) -> str:
        return "csv"

    def export(self, records: Sequence[TrackableRecord]) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "Record ID",
                "Category",
                "Type",
                "Title",
                "Status",
                "Priority",
                "Urgency Score",
                "Department",
                "Assigned Officer",
                "Location",
                "SLA Hours",
                "Updated At",
            ]
        )
        for rec in records:
            writer.writerow(
                [
                    rec.record_id,
                    rec.record_category(),
                    rec.__class__.__name__,
                    rec.title,
                    rec.status,
                    rec.priority,
                    rec.calculate_urgency_score(),
                    rec.department_id,
                    rec.assigned_officer_id or "UNASSIGNED",
                    rec.location,
                    rec.get_sla_hours(),
                    rec.updated_at,
                ]
            )
        return buffer.getvalue()


class CaseBriefTextExporter(ReportExporter):
    """Exports human-readable briefing dossier for officers and supervisors."""

    @property
    def content_type(self) -> str:
        return "text/plain"

    @property
    def file_extension(self) -> str:
        return "txt"

    def export(self, records: Sequence[TrackableRecord]) -> str:
        lines = ["=" * 72, "UNIFIED POLICE & VERIFICATION COMMAND BRIEF", "=" * 72, ""]
        for rec in sorted(records, reverse=True):
            lines.append(f"[{rec.record_id}] {rec.title} ({rec.__class__.__name__})")
            lines.append(
                f"  Category: {rec.record_category()} | Status: {rec.status} | "
                f"Priority: {rec.priority} (Urgency {rec.calculate_urgency_score()}/100)"
            )
            lines.append(
                f"  Department: {rec.department_id} | Officer: {rec.assigned_officer_id or 'Unassigned'} | "
                f"Location: {rec.location or 'N/A'}"
            )
            lines.append(f"  Summary: {rec.description}")
            lines.append("  SOP Checklist:")
            for step in rec.get_required_checklist():
                lines.append(f"    - [ ] {step}")
            lines.append("-" * 72)
        return "\n".join(lines)
