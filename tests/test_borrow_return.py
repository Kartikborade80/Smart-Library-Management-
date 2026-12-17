"""Functional and concurrency integration tests for checkout, returns, and holds."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app.services.library_service import LibraryService
from database.db import db


@pytest.fixture(autouse=True)
def run_around_tests():
    """Reset the in-memory store before and after each test."""
    db.reset()
    yield
    db.reset()


def test_borrow_and_return_book_lifecycle():
    initial_avail = db.books["B001"]["available_copies"]
    loan = LibraryService.borrow_book("M001", "B001")
    assert loan["status"] == "ACTIVE"
    assert db.books["B001"]["available_copies"] == initial_avail - 1
    assert db.users["M001"]["active_loans"] == 1

    return_record = LibraryService.return_book("M001", "B001")
    assert return_record["status"] == "RETURNED"
    assert db.books["B001"]["available_copies"] == initial_avail
    assert db.users["M001"]["active_loans"] == 0


def test_student_quota_enforcement_and_suspended_block():
    # Suspended member cannot borrow or reserve
    LibraryService.add_user(
        "M099", "Suspended Member", "susp@example.edu", "Student", status="Suspended"
    )
    with pytest.raises(ValueError, match="suspended"):
        LibraryService.borrow_book("M099", "B001")
    with pytest.raises(ValueError, match="suspended"):
        LibraryService.add_reservation("M099", "B005")

    # Student M001 quota is 3
    LibraryService.add_book("B10", "Book 1", "Auth", "111", 5)
    LibraryService.add_book("B20", "Book 2", "Auth", "222", 5)
    LibraryService.add_book("B30", "Book 3", "Auth", "333", 5)
    LibraryService.add_book("B40", "Book 4", "Auth", "444", 5)

    LibraryService.borrow_book("M001", "B10")
    LibraryService.borrow_book("M001", "B20")
    LibraryService.borrow_book("M001", "B30")

    with pytest.raises(ValueError, match="quota exceeded"):
        LibraryService.borrow_book("M001", "B40")


def test_faculty_quota_and_out_of_stock():
    # Faculty M003 quota is 5
    for idx in range(1, 7):
        LibraryService.add_book(f"BF{idx}", f"Title {idx}", "Auth", f"999-{idx}", 2)

    for idx in range(1, 6):
        LibraryService.borrow_book("M003", f"BF{idx}")

    with pytest.raises(ValueError, match="quota exceeded"):
        LibraryService.borrow_book("M003", "BF6")

    # B005 starts with 0 available copies
    with pytest.raises(ValueError, match="out of stock"):
        LibraryService.borrow_book("M002", "B005")


def test_overdue_return_calculates_fine():
    loan = LibraryService.borrow_book("M001", "B001")
    past_due = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    db.loans[0]["due_at"] = past_due

    overdue_loans = LibraryService.list_loans(status="OVERDUE")
    assert len(overdue_loans) == 1
    assert overdue_loans[0]["loan_id"] == loan["loan_id"]

    returned = LibraryService.return_book("M001", "B001")
    assert returned["is_overdue"] is True
    assert returned["overdue_days"] >= 3
    assert returned["fine_amount"] >= 3.0


def test_return_without_active_loan_fails():
    with pytest.raises(ValueError, match="No active loan"):
        LibraryService.return_book("M001", "B001")


def test_concurrent_borrow_thread_safety():
    LibraryService.add_book("B_RACE", "Concurrency Book", "Author", "888", 2)
    LibraryService.add_user("M010", "User 10", "u10@example.com", "Student")
    users = ["M001", "M002", "M003", "M010"]

    def attempt(uid):
        try:
            LibraryService.borrow_book(uid, "B_RACE")
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(attempt, users))

    assert sum(outcomes) == 2
    assert db.books["B_RACE"]["available_copies"] == 0


def test_loan_renewal_and_seeded_pending_reservation():
    # R001 is seeded as Pending for M003 on B005 (available=0)
    pending = LibraryService.list_reservations(status="Pending")
    assert len(pending) == 1
    assert pending[0]["reservation_id"] == "R001"
    assert pending[0]["user_id"] == "M003"

    # Adding a copy to B005 automatically promotes R001 to Ready
    LibraryService.update_book("B005", total_copies=4)
    ready = LibraryService.list_reservations(status="Ready")
    assert len(ready) == 1
    assert ready[0]["reservation_id"] == "R001"

    # Issuing B005 to M003 fulfills R001
    loan = LibraryService.borrow_book("M003", "B005")
    assert LibraryService.list_reservations(status="Fulfilled")[0]["reservation_id"] == "R001"

    # Renew up to 2 times, block 3rd
    r1 = LibraryService.renew_loan(loan["loan_id"])
    assert r1["renewals"] == 1
    r2 = LibraryService.renew_loan(loan["loan_id"])
    assert r2["renewals"] == 2
    with pytest.raises(ValueError, match="Maximum renewal limit"):
        LibraryService.renew_loan(loan["loan_id"])
