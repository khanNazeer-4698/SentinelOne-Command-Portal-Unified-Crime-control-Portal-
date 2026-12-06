# SentinelOne — Unified Police, Crime & Verification Command Dashboard

A Python **Object-Oriented Programming (OOP)** college project delivering **one unified command dashboard** for managing criminal investigations, police background verifications, tamper-evident evidence custody, role-based access control, automated cross-registry matching, and inter-department coordination.

---

## Key Capabilities

- **Dedicated Officer Login & Separate Workspaces**: Every officer signs in at `/login` with their badge number and PBKDF2-HMAC-SHA256 hashed password (`Officer.verify_password()`) and lands on **My Officer Desk** showing their directly assigned cases, department queue, and incoming inter-department tasks.
- **Crime Cases Tracker**: Track standard crimes (`CrimeCase`), cyber frauds (`CyberCrimeCase`), and missing persons (`MissingPersonCase`) with FIR numbers, suspects, SLA timers, and polymorphic checklists.
- **Police Verification Desk**: Manage Passport (`PassportVerification`), Employment (`EmploymentVerification`), Arms License (`ArmsLicenseVerification`), Tenant, and Character verifications with real-time Identity / Address / Criminal-Hit screening.
- **Server-Enforced Role-Based Access Control (RBAC)**: Each logged-in officer's `role_id` (*Commissioner*, *Investigator*, *Forensics*, or *Verification Officer*) enforces department permissions via `PermissionPolicy` at the service & API layer.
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