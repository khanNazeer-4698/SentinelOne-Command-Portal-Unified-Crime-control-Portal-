# SentinelOne — Unified Police, Crime & Verification Command Dashboard

A Python **Object-Oriented Programming (OOP)** college project delivering **one unified command dashboard** for managing criminal investigations, police background verifications, tamper-evident evidence custody, role-based access control, automated cross-registry matching, and inter-department coordination.

---

## Key Capabilities

- **Dedicated Officer Login & Separate Workspaces**: Every officer signs in at `/login` with their badge number and PBKDF2-HMAC-SHA256 hashed password (`Officer.verify_password()`) and lands on **My Officer Desk** showing their directly assigned cases, department queue, and incoming inter-department tasks.
- **Crime Cases Tracker**: Track standard crimes (`CrimeCase`), cyber frauds (`CyberCrimeCase`), and missing persons (`MissingPersonCase`) with FIR numbers, suspects, SLA timers, and polymorphic checklists.
- **Police Verification Desk**: Manage Passport (`PassportVerification`), Employment (`EmploymentVerification`), Arms License (`ArmsLicenseVerification`), Tenant, and Character verifications with real-time Identity / Address / Criminal-Hit screening.
- **Server-Enforced Role-Based Access Control (RBAC)**: Each logged-in officer's `role_id` (*Commissioner*, *Investigator*, *Forensics*, or *Verification Officer*) enforces department permissions via `PermissionPolicy` at the service & API layer.

### Demo Officer Login Credentials

| Officer | Badge Number | Password | Department | RBAC Role |
|---|---|---|---|---|
| Comm. Meera Deshpande | `CMD-0001` | `command123` | Central Command HQ | `COMMISSIONER` |
| Insp. Aarav Sharma | `POL-1042` | `officer123` | Crime Investigation Branch | `INVESTIGATOR` |
| SI Meera Nair | `POL-2088` | `officer123` | Cyber Crime & Digital Forensics | `INVESTIGATOR` |
| Insp. Vikram Rathore | `POL-3115` | `officer123` | Police Verification & Clearance Unit | `VERIFICATION_OFFICER` |
| Dr. Kavita Rao | `LAB-4012` | `officer123` | State Forensics & Ballistics Lab | `FORENSICS` |
| SI Rohan Deshmukh | `POL-5091` | `officer123` | Missing Persons & Special Victims | `INVESTIGATOR` |
- **Automated Cross-Registry Matcher**: Automatically flags verification applicants whose name, phone, or ID matches suspects or flagged records in the crime registry.
- **Tamper-Evident SHA-256 Chain**: Both Evidence Chain-of-Custody logs and System Audit Logs are cryptographically hash-chained with one-click integrity verification.
- **Printable Official Documents**: Generate printable **Police Clearance Certificates (PCC)** and **FIR Investigation Dossiers** with SHA-256 document verification codes.
- **Interactive Analytics & Live OOP Inspector**: Built-in SVG charts, live SLA countdown timers, a one-click **Incident Simulator** for presentations, and a **Live OOP Inspector** tab showing runtime MRO and polymorphic method outputs.

---

## OOP Architecture & Design Patterns

```mermaid
classDiagram
    class AuditableMixin {
        +created_at: str
        +updated_at: str
        +timeline: list
        +add_timeline_event()
    }
    class Person {
        <<abstract>>
        +person_id: str
        +full_name: str
        +get_role()* str
        +get_role_summary()* str
    }
    class Officer
    class Citizen
    class Suspect

    Person <|-- Officer
    Person <|-- Citizen
    Person <|-- Suspect

    class TrackableRecord {
        <<abstract>>
        +record_id: str
        +status: str
        +priority: str
        +transition_status()
        +calculate_urgency_score()* int
        +get_required_checklist()* list
        +get_sla_hours()* int
        +get_sla_status() dict
    }
    AuditableMixin <|-- TrackableRecord
    TrackableRecord <|-- CrimeCase
    CrimeCase <|-- CyberCrimeCase
    CrimeCase <|-- MissingPersonCase
    TrackableRecord <|-- VerificationRequest
    VerificationRequest <|-- PassportVerification
    VerificationRequest <|-- EmploymentVerification
    VerificationRequest <|-- ArmsLicenseVerification

    CrimeCase "1" *-- "*" EvidenceItem : SHA-256 custody
```

### OOP Concepts & Design Patterns Map (Viva Guide)

| OOP Concept / Pattern | Location | Explanation |
|---|---|---|
| **Abstraction** | `src/models/base.py`, `src/repositories/base_repo.py` | `Person`, `TrackableRecord`, `BaseRepository`, `PermissionPolicy`, `MatchRule`, `DocumentTemplate`, and `ReportExporter` define abstract contracts via `ABC`. |
| **Inheritance & Polymorphism** | `src/models/crime_case.py`, `src/models/verification.py` | Subclasses override `calculate_urgency_score()`, `get_sla_hours()`, and `get_required_checklist()`. |
| **Encapsulation & State Machine** | `TrackableRecord.transition_status()` | Internal `_status` and `_timeline` are protected; illegal status transitions raise `InvalidTransitionError`. |
| **Policy Pattern (RBAC)** | `src/patterns/policy.py` | `CommissionerPolicy`, `InvestigatorPolicy`, `ForensicAnalystPolicy`, and `VerificationOfficerPolicy` enforce role permissions (`DepartmentAccessError`). |
| **Specification Pattern (Auto-Matcher)** | `src/patterns/matcher.py` | `SuspectNameMatchRule`, `PhoneMatchRule`, and `IdNumberMatchRule` evaluate cross-registry risk matches. |
| **Template Method Pattern** | `src/patterns/document_template.py` | `DocumentTemplate.render_html()` defines the fixed official header/seal/footer while `ClearanceCertificateTemplate` and `FIRDossierTemplate` customize the body. |
| **Observer & Hash Chaining** | `src/patterns/observer.py`, `src/models/evidence.py`, `src/repositories/sqlite_repo.py` | `EventBus` notifies `AuditLogObserver` and `HighPriorityAlertObserver`; custody & audit logs maintain SHA-256 chains. |
| **Factory, Strategy & Repository** | `src/patterns/factory.py`, `exporter.py`, `sqlite_repo.py` | `RecordFactory` instantiates subclasses; `ReportExporter` exports CSV/JSON/TXT; `SQLiteRepository` persists domain objects. |

---

## How to Run

### 1. Run Unit & API Tests
```bash
python -m unittest discover -s tests -v
```

### 2. Run the OOP Terminal Demo
```bash
python cli_demo.py
```

### 3. Launch the Unified Web Dashboard
```bash
python run.py
```
Then open `http://127.0.0.1:5000` in your browser.
