"""Book entity and schema validation for Enterprise Smart Library."""

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class Book:
    """Represents a catalog book item with inventory copy tracking."""

    book_id: str
    title: str
    author: str
    isbn: str
    total_copies: int = 1
    available_copies: Optional[int] = None
    category: str = "General"
    shelf_location: str = "Main Stack"

    def __post_init__(self) -> None:
        self.book_id = self._clean_required(self.book_id)
        self.title = self._clean_required(self.title)
        self.author = self._clean_required(self.author)
        self.isbn = self._clean_required(self.isbn)

        if not all([self.book_id, self.title, self.author, self.isbn]):
            raise ValueError("All book fields (book_id, title, author, isbn) are mandatory.")

        if isinstance(self.total_copies, bool) or not isinstance(self.total_copies, int):
            raise ValueError("Total copies must be an integer.")
        if self.total_copies < 1:
            raise ValueError("Total copies must be at least 1.")

        if self.available_copies is None:
            self.available_copies = self.total_copies
        elif (
            isinstance(self.available_copies, bool)
            or not isinstance(self.available_copies, int)
        ):
            raise ValueError("Available copies must be an integer.")
        elif self.available_copies < 0 or self.available_copies > self.total_copies:
            raise ValueError("Available copies must be between 0 and total copies.")

        self.category = self._clean_optional(self.category, "General")
        self.shelf_location = self._clean_optional(self.shelf_location, "Main Stack")

    @staticmethod
    def _clean_required(value: Any) -> str:
        if not isinstance(value, str):
            return ""
        return value.strip()

    @staticmethod
    def _clean_optional(value: Any, default: str) -> str:
        if isinstance(value, str) and value.strip():
            return value.strip()
        return default

    def to_dict(self) -> Dict[str, Any]:
        """Serialize Book entity to a JSON-compatible dictionary."""
        return {
            "book_id": self.book_id,
            "title": self.title,
            "author": self.author,
            "isbn": self.isbn,
            "total_copies": self.total_copies,
            "available_copies": self.available_copies,
            "category": self.category,
            "shelf_location": self.shelf_location,
        }
