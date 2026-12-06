"""Design patterns package exports."""

from src.patterns.document_template import (
    ClearanceCertificateTemplate,
    DocumentRendererFactory,
    DocumentTemplate,
    FIRDossierTemplate,
)
from src.patterns.exporter import (
    CSVReportExporter,
    CaseBriefTextExporter,
    JSONReportExporter,
    ReportExporter,
)
from src.patterns.factory import RecordFactory
from src.patterns.matcher import (
    CompositeRegistryMatcher,
    IdNumberMatchRule,
    MatchHit,
    MatchRule,
    PhoneMatchRule,
    SuspectNameMatchRule,
)
from src.patterns.observer import (
    AuditLogObserver,
    DomainEvent,
    EventBus,
    EventObserver,
    HighPriorityAlertObserver,
)
from src.patterns.policy import (
    CommissionerPolicy,
    DepartmentHeadPolicy,
    ForensicAnalystPolicy,
    InvestigatorPolicy,
    PermissionPolicy,
    RolePolicyRegistry,
    VerificationOfficerPolicy,
)

__all__ = [
    "AuditLogObserver",
    "DomainEvent",
    "EventBus",
    "EventObserver",
    "HighPriorityAlertObserver",
    "RecordFactory",
    "ReportExporter",
    "CSVReportExporter",
    "JSONReportExporter",
    "CaseBriefTextExporter",
    "PermissionPolicy",
    "CommissionerPolicy",
    "InvestigatorPolicy",
    "ForensicAnalystPolicy",
    "VerificationOfficerPolicy",
    "RolePolicyRegistry",
    "MatchHit",
    "MatchRule",
    "SuspectNameMatchRule",
    "PhoneMatchRule",
    "IdNumberMatchRule",
    "CompositeRegistryMatcher",
    "DocumentTemplate",
    "ClearanceCertificateTemplate",
    "FIRDossierTemplate",
    "DocumentRendererFactory",
]
