"""User entity, membership types, status validation, and borrowing quota rules."""

from datetime import datetime, timezone
import re
from dataclasses import dataclass
from typing import Any, Dict

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ROLE_QUOTAS = {
    "Student": 3,
    "Standard": 3,
    "Faculty": 5,
}
ROLE_LOAN_DAYS = {
    "Student": 14,
    "Standard": 14,
    "Faculty": 30,
}
VALID_STATUSES = ("Active", "Suspended")


@dataclass
class User:
    """Represents a library member with membership type, status, and quota rules."""

    user_id: str
    name: str
    email: str
    role: str = "Student"
    active_loans: int = 0
    status: str = "Active"
    join_date: str = ""
    department: str = "General"

    def __post_init__(self) -> None:
        self.user_id = self._clean_required(self.user_id)
        self.name = self._clean_required(self.name)
        self.email = self._clean_required(self.email)

        if not all([self.user_id, self.name, self.email]):
            raise ValueError("All user fields (user_id, name, email) are mandatory.")

        if not EMAIL_PATTERN.match(self.email):
            raise ValueError(f"Invalid email address format: '{self.email}'.")

        self.role = self._normalize_role(self.role)
        self.status = self._normalize_status(self.status)

        if isinstance(self.active_loans, bool) or not isinstance(self.active_loans, int):
            raise ValueError("Active loans must be an integer.")
        if self.active_loans < 0:
            raise ValueError("Active loans cannot be negative.")

        if isinstance(self.join_date, str) and self.join_date.strip():
            self.join_date = self.join_date.strip()
        else:
            self.join_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        if isinstance(self.department, str) and self.department.strip():
            self.department = self.department.strip()
        else:
            self.department = "General"

    @staticmethod
    def _clean_required(value: Any) -> str:
        if not isinstance(value, str):
            return ""
        return value.strip()

    @staticmethod
    def _normalize_role(role: Any) -> str:
        if not isinstance(role, str) or not role.strip():
            raise ValueError(
                "Membership type must be 'Student', 'Faculty', or 'Standard'."
            )
        normalized = role.strip().capitalize()
        if normalized not in ROLE_QUOTAS:
            raise ValueError(
                f"Invalid role '{role}'. Allowed roles: Student, Faculty, Standard."
            )
        return normalized

    @staticmethod
    def _normalize_status(status: Any) -> str:
        if not isinstance(status, str) or not status.strip():
            return "Active"
        normalized = status.strip().capitalize()
        if normalized not in VALID_STATUSES:
            raise ValueError(
                f"Invalid member status '{status}'. Allowed statuses: Active, Suspended."
            )
        return normalized

    @property
    def max_quota(self) -> int:
        """Return the maximum concurrent loan limit for the member's type."""
        return ROLE_QUOTAS[self.role]

    @property
    def loan_period_days(self) -> int:
        """Return the standard loan duration in days for the member's type."""
        return ROLE_LOAN_DAYS[self.role]

    def to_dict(self) -> Dict[str, Any]:
        """Serialize User entity to a JSON-compatible dictionary."""
        return {
            "user_id": self.user_id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "status": self.status,
            "join_date": self.join_date,
            "active_loans": self.active_loans,
            "max_quota": self.max_quota,
            "department": self.department,
        }
