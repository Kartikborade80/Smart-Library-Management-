"""Unit tests for book catalog validation, search, updates, and deletion."""

import pytest

from app.services.library_service import LibraryService
from database.db import db


@pytest.fixture(autouse=True)
def run_around_tests():
    """Reset the in-memory store before and after each test."""
    db.reset()
    yield
    db.reset()


def test_seeded_books_match_exact_catalog():
    books = LibraryService.search_books()
    assert len(books) == 17
    assert db.books["B001"]["title"] == "Clean Code"
    assert db.books["B001"]["available_copies"] == 2
    assert db.books["B005"]["available_copies"] == 0
    assert db.books["B006"]["title"] == "Artificial Intelligence: A Modern Approach"
    assert db.books["B013"]["available_copies"] == 0
    assert db.books["B017"]["title"] == "Zero to One"


def test_add_book_success():
    book = LibraryService.add_book(
        book_id="B100",
        title="Release It!",
        author="Michael T. Nygard",
        isbn="978-1680502398",
        total_copies=4,
        category="Software Engineering",
        shelf_location="SE-110",
    )
    assert book["book_id"] == "B100"
    assert book["total_copies"] == 4
    assert book["available_copies"] == 4
    assert book["category"] == "Software Engineering"


def test_add_book_validation_errors():
    with pytest.raises(ValueError, match="mandatory"):
        LibraryService.add_book("", "Title", "Author", "123", 1)

    with pytest.raises(ValueError, match="at least 1"):
        LibraryService.add_book("B101", "Zero Copies", "Author", "123", 0)

    with pytest.raises(ValueError, match="integer"):
        LibraryService.add_book("B102", "Bool Copies", "Author", "123", True)

    with pytest.raises(ValueError, match="already exists"):
        LibraryService.add_book("B001", "Duplicate", "Author", "978-0000000000", 2)


def test_search_books_by_query_and_filters():
    results = LibraryService.search_books("Deep Learning")
    assert len(results) == 1
    assert results[0]["book_id"] == "B008"

    isbn_results = LibraryService.search_books("978-0735211292")
    assert len(isbn_results) == 1
    assert isbn_results[0]["book_id"] == "B003"

    cat_results = LibraryService.search_books(category="Cybersecurity")
    assert len(cat_results) == 1
    assert cat_results[0]["book_id"] == "B015"


def test_update_book_and_stock_constraints():
    # B002 initially has total=3, available=1 (2 copies out)
    updated = LibraryService.update_book("B002", total_copies=5, shelf_location="DS-205")
    assert updated["total_copies"] == 5
    assert updated["available_copies"] == 3
    assert updated["shelf_location"] == "DS-205"

    with pytest.raises(ValueError, match="at least 1"):
        LibraryService.update_book("B002", total_copies=0)

    with pytest.raises(ValueError, match="currently loaned"):
        LibraryService.update_book("B002", total_copies=1)


def test_delete_book_lifecycle():
    # B001 has 2 checked-out copies initially, so cannot be deleted
    with pytest.raises(ValueError, match="checked out"):
        LibraryService.delete_book("B001")

    # B004 has all 2 of 2 copies available, so it can be deleted cleanly
    LibraryService.borrow_book("M001", "B004")
    with pytest.raises(ValueError, match="checked out"):
        LibraryService.delete_book("B004")

    LibraryService.return_book("M001", "B004")
    assert LibraryService.delete_book("B004") is True
    assert LibraryService.get_book("B004") is None


def test_direct_available_copies_update_and_force_delete():
    # Update B005 available_copies directly from 0 to 2 -> promotes R001 to Ready
    updated = LibraryService.update_book("B005", available_copies=2)
    assert updated["available_copies"] == 2
    assert updated["total_copies"] == 3
    ready = LibraryService.list_reservations(status="Ready")
    assert any(r["reservation_id"] == "R001" for r in ready)

    with pytest.raises(ValueError, match="between 0 and total copies"):
        LibraryService.update_book("B005", available_copies=5)

    # Seeded B001 has 0 active tracked loans so force=True removes it cleanly
    assert LibraryService.delete_book("B001", force=True) is True
    assert LibraryService.get_book("B001") is None

    # Active tracked loan still blocks even force=True until returned
    LibraryService.borrow_book("M001", "B002")
    with pytest.raises(ValueError, match="active loan"):
        LibraryService.delete_book("B002", force=True)
