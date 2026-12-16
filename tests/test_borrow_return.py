"""Functional and concurrency integration tests for checkout and return flows."""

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
    loan = LibraryService.borrow_book("U101", "B001")
    assert loan["status"] == "ACTIVE"
    assert db.books["B001"]["available_copies"] == initial_avail - 1
    assert db.users["U101"]["active_loans"] == 1

    return_record = LibraryService.return_book("U101", "B001")
    assert return_record["status"] == "RETURNED"
    assert db.books["B001"]["available_copies"] == initial_avail
    assert db.users["U101"]["active_loans"] == 0


def test_student_quota_enforcement():
    # Student U101 quota is 3
    LibraryService.add_book("B10", "Book 1", "Auth", "111", 5)
    LibraryService.add_book("B20", "Book 2", "Auth", "222", 5)
    LibraryService.add_book("B30", "Book 3", "Auth", "333", 5)
    LibraryService.add_book("B40", "Book 4", "Auth", "444", 5)

    LibraryService.borrow_book("U101", "B10")
    LibraryService.borrow_book("U101", "B20")
    LibraryService.borrow_book("U101", "B30")

    with pytest.raises(ValueError, match="quota exceeded"):
        LibraryService.borrow_book("U101", "B40")


def test_faculty_quota_and_out_of_stock():
    # Faculty U102 quota is 5
    for idx in range(1, 7):
        LibraryService.add_book(f"BF{idx}", f"Title {idx}", "Auth", f"999-{idx}", 2)

    for idx in range(1, 6):
        LibraryService.borrow_book("U102", f"BF{idx}")

    with pytest.raises(ValueError, match="quota exceeded"):
        LibraryService.borrow_book("U102", "BF6")

    LibraryService.add_book("B_SINGLE", "Rare Edition", "Author", "777", 1)
    LibraryService.borrow_book("U101", "B_SINGLE")
    with pytest.raises(ValueError, match="out of stock"):
        LibraryService.borrow_book("U103", "B_SINGLE")


def test_overdue_return_calculates_fine():
    loan = LibraryService.borrow_book("U101", "B001")
    # Simulate a due date 3 days in the past
    past_due = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    db.loans[0]["due_at"] = past_due

    overdue_loans = LibraryService.list_loans(status="OVERDUE")
    assert len(overdue_loans) == 1
    assert overdue_loans[0]["loan_id"] == loan["loan_id"]

    returned = LibraryService.return_book("U101", "B001")
    assert returned["is_overdue"] is True
    assert returned["overdue_days"] >= 3
    assert returned["fine_amount"] >= 3.0


def test_return_without_active_loan_fails():
    with pytest.raises(ValueError, match="No active loan"):
        LibraryService.return_book("U101", "B001")


def test_concurrent_borrow_thread_safety():
    LibraryService.add_book("B_RACE", "Concurrency Book", "Author", "888", 2)
    users = ["U101", "U102", "U103", "U104"]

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


def test_loan_renewal_and_reservation_lifecycle():
    LibraryService.add_book("B_HOLD", "Holdable Book", "Author", "978-9999999999", 1)
    loan = LibraryService.borrow_book("U101", "B_HOLD")

    # Renew up to 2 times, block 3rd
    r1 = LibraryService.renew_loan(loan["loan_id"])
    assert r1["renewals"] == 1
    r2 = LibraryService.renew_loan(loan["loan_id"])
    assert r2["renewals"] == 2
    with pytest.raises(ValueError, match="Maximum renewal limit"):
        LibraryService.renew_loan(loan["loan_id"])

    # Place reservation while out of stock
    hold = LibraryService.add_reservation("U102", "B_HOLD")
    assert hold["status"] == "WAITING"

    # Returning the book automatically transitions hold to READY
    LibraryService.return_book("U101", "B_HOLD")
    holds = LibraryService.list_reservations(status="READY")
    assert len(holds) == 1
    assert holds[0]["reservation_id"] == hold["reservation_id"]

    # Checking out fulfills the reservation
    LibraryService.borrow_book("U102", "B_HOLD")
    assert LibraryService.list_reservations(status="FULFILLED")[0]["user_id"] == "U102"
