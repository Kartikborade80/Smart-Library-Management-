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


def test_add_book_success():
    book = LibraryService.add_book(
        book_id="B100",
        title="The Pragmatic Programmer",
        author="David Thomas & Andrew Hunt",
        isbn="978-0135957059",
        total_copies=4,
        category="Software Design",
        shelf_location="SE-204",
    )
    assert book["book_id"] == "B100"
    assert book["total_copies"] == 4
    assert book["available_copies"] == 4
    assert book["category"] == "Software Design"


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
    results = LibraryService.search_books("Algorithms")
    assert len(results) == 1
    assert results[0]["book_id"] == "B004"

    isbn_results = LibraryService.search_books("978-0321601919")
    assert len(isbn_results) == 1
    assert isbn_results[0]["book_id"] == "B002"

    cat_results = LibraryService.search_books(category="Mathematics")
    assert len(cat_results) == 1
    assert cat_results[0]["book_id"] == "B005"


def test_update_book_and_stock_constraints():
    LibraryService.borrow_book("U101", "B002")  # B002 now has 2/3 available, 1 out
    updated = LibraryService.update_book("B002", total_copies=5, shelf_location="CS-999")
    assert updated["total_copies"] == 5
    assert updated["available_copies"] == 4
    assert updated["shelf_location"] == "CS-999"

    with pytest.raises(ValueError, match="at least 1"):
        LibraryService.update_book("B002", total_copies=0)

    LibraryService.borrow_book("U102", "B002")  # 2 out
    with pytest.raises(ValueError, match="currently loaned"):
        LibraryService.update_book("B002", total_copies=1)


def test_delete_book_lifecycle():
    LibraryService.borrow_book("U101", "B001")
    with pytest.raises(ValueError, match="checked out"):
        LibraryService.delete_book("B001")

    LibraryService.return_book("U101", "B001")
    assert LibraryService.delete_book("B001") is True
    assert LibraryService.get_book("B001") is None
