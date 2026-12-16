"""Web UI routes package for Enterprise Smart Library Management Platform."""

from flask import Blueprint, render_template

from app.services.library_service import LibraryService

web_bp = Blueprint("web", __name__)


@web_bp.route("/", methods=["GET"])
@web_bp.route("/dashboard", methods=["GET"])
def dashboard():
    """Serve the interactive Library Circulation & Catalog Management Portal."""
    initial_stats = LibraryService.get_stats()
    initial_books = LibraryService.search_books()
    initial_users = LibraryService.list_users()
    initial_loans = LibraryService.list_loans()
    return render_template(
        "dashboard.html",
        stats=initial_stats,
        books=initial_books,
        users=initial_users,
        loans=initial_loans,
    )
