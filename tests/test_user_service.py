"""Unit tests for user registration, validation, quotas, and deletion rules."""

import pytest

from app.services.library_service import LibraryService
from database.db import db


@pytest.fixture(autouse=True)
def run_around_tests():
    """Reset the in-memory store before and after each test."""
    db.reset()
    yield
    db.reset()


def test_add_user_success():
    user = LibraryService.add_user("U200", "Grace Hopper", "grace@navy.mil", "Faculty")
    assert user["user_id"] == "U200"
    assert user["name"] == "Grace Hopper"
    assert user["role"] == "Faculty"
    assert user["max_quota"] == 5
    assert user["active_loans"] == 0


def test_add_duplicate_user_raises_error():
    with pytest.raises(ValueError, match="already exists"):
        LibraryService.add_user("U101", "Duplicate Alice", "alice2@edu.com")


def test_delete_user_with_loans_fails():
    LibraryService.borrow_book("U101", "B001")
    with pytest.raises(ValueError, match="with active book loans"):
        LibraryService.delete_user("U101")


def test_add_user_validation_errors():
    with pytest.raises(ValueError, match="mandatory"):
        LibraryService.add_user("   ", "No ID", "valid@edu.com")

    with pytest.raises(ValueError, match="Invalid email"):
        LibraryService.add_user("U201", "Bad Email", "not-an-email")

    with pytest.raises(ValueError, match="Invalid role"):
        LibraryService.add_user("U202", "Bad Role", "valid@edu.com", "Admin")


def test_list_and_delete_user_success():
    LibraryService.add_user("U205", "Ada Lovelace", "ada@university.edu", "faculty")
    faculty_users = LibraryService.list_users(role="Faculty")
    assert any(u["user_id"] == "U205" for u in faculty_users)

    assert LibraryService.delete_user("U205") is True
    assert LibraryService.get_user("U205") is None

    with pytest.raises(ValueError, match="not found"):
        LibraryService.delete_user("U999")
