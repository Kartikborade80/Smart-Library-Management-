"""Unit tests for member registration, validation, quotas, status, and deletion."""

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
    user = LibraryService.add_user("M010", "Grace Hopper", "grace@navy.mil", "Faculty")
    assert user["user_id"] == "M010"
    assert user["name"] == "Grace Hopper"
    assert user["role"] == "Faculty"
    assert user["status"] == "Active"
    assert user["max_quota"] == 5
    assert user["active_loans"] == 0


def test_add_duplicate_user_raises_error():
    with pytest.raises(ValueError, match="already exists"):
        LibraryService.add_user("M001", "Duplicate Aarav", "aarav2@example.com")


def test_delete_user_with_loans_fails():
    LibraryService.borrow_book("M001", "B001")
    with pytest.raises(ValueError, match="with active book loans"):
        LibraryService.delete_user("M001")


def test_add_user_validation_errors():
    with pytest.raises(ValueError, match="mandatory"):
        LibraryService.add_user("   ", "No ID", "valid@example.com")

    with pytest.raises(ValueError, match="Invalid email"):
        LibraryService.add_user("M011", "Bad Email", "not-an-email")

    with pytest.raises(ValueError, match="Invalid role"):
        LibraryService.add_user("M012", "Bad Role", "valid@example.com", "Admin")

    with pytest.raises(ValueError, match="Invalid member status"):
        LibraryService.add_user(
            "M013", "Bad Status", "valid@example.com", "Standard", status="Archived"
        )


def test_list_update_and_delete_user_success():
    faculty_users = LibraryService.list_users(role="Faculty")
    assert any(u["user_id"] == "M003" for u in faculty_users)

    LibraryService.add_user("M015", "Ada Lovelace", "ada@example.com", "standard")
    standard_users = LibraryService.list_users(role="Standard")
    assert any(u["user_id"] == "M015" for u in standard_users)

    updated = LibraryService.update_user("M015", status="Suspended")
    assert updated["status"] == "Suspended"
    suspended = LibraryService.list_users(status="Suspended")
    assert [u["user_id"] for u in suspended] == ["M015"]

    assert LibraryService.delete_user("M015") is True
    assert LibraryService.get_user("M015") is None

    with pytest.raises(ValueError, match="not found"):
        LibraryService.delete_user("M999")


def test_auto_generate_student_and_faculty_member_ids():
    s1 = LibraryService.add_user(
        None, "Student One", "s1@example.edu", "Student", auto_generate_id=True
    )
    s2 = LibraryService.add_user(
        None, "Student Two", "s2@example.edu", "Student", auto_generate_id=True
    )
    f1 = LibraryService.add_user(
        None, "Faculty One", "f1@example.edu", "Faculty", auto_generate_id=True
    )
    std1 = LibraryService.add_user(
        None, "Standard One", "std1@example.edu", "Standard", auto_generate_id=True
    )

    assert s1["user_id"] == "STU-001"
    assert s2["user_id"] == "STU-002"
    assert f1["user_id"] == "FAC-001"
    assert std1["user_id"] == "STD-001"

    # Reconfigure Student prefix to M with no separator -> detects M001..M008 -> M009
    cfg = LibraryService.update_id_config(
        student_prefix="M", faculty_prefix="PROF", separator="", padding=3
    )
    assert cfg["previews"]["Student"] == "M009"
    assert cfg["previews"]["Faculty"] == "PROF001"
    s3 = LibraryService.add_user(
        None, "Student Nine", "s9@example.edu", "Student", auto_generate_id=True
    )
    assert s3["user_id"] == "M009"
