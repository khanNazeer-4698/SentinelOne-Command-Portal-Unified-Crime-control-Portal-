"""Custom domain exception hierarchy for the Police & Verification Command Dashboard."""


class DashboardError(Exception):
    """Base exception for all domain and workflow errors in the system."""

    def __init__(self, message: str, code: str = "DASHBOARD_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class ValidationError(DashboardError):
    """Raised when input data violates domain validation rules."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="VALIDATION_ERROR")


class RecordNotFoundError(DashboardError):
    """Raised when a requested case, verification, officer, or department does not exist."""

    def __init__(self, entity: str, record_id: str) -> None:
        super().__init__(f"{entity} with ID '{record_id}' was not found.", code="NOT_FOUND")
        self.entity = entity
        self.record_id = record_id


class InvalidTransitionError(DashboardError):
    """Raised when a state machine status transition is not permitted."""

    def __init__(self, record_id: str, current_status: str, target_status: str) -> None:
        super().__init__(
            f"Record '{record_id}' cannot transition from '{current_status}' to '{target_status}'.",
            code="INVALID_TRANSITION",
        )
        self.record_id = record_id
        self.current_status = current_status
        self.target_status = target_status


class DuplicateRecordError(DashboardError):
    """Raised when attempting to create a duplicate unique record."""

    def __init__(self, entity: str, identifier: str) -> None:
        super().__init__(f"{entity} '{identifier}' already exists.", code="DUPLICATE_RECORD")


class DepartmentAccessError(DashboardError):
    """Raised when an operation is attempted by an unauthorized or mismatched department."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="DEPARTMENT_ACCESS_ERROR")


class AuthenticationError(DashboardError):
    """Raised when officer login credentials are invalid or session is unauthenticated."""

    def __init__(self, message: str = "Invalid badge number or password.") -> None:
        super().__init__(message, code="AUTHENTICATION_ERROR")
