"""Web UI routes package for Enterprise Smart Library Management Platform."""

from flask import Blueprint, Response, render_template

from app.services.library_service import LibraryService

web_bp = Blueprint("web", __name__)

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
    'stroke="#1b365d" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>'
    '<path d="M9 7h6"/><path d="M9 11h6"/></svg>'
)


@web_bp.route("/", methods=["GET"])
@web_bp.route("/dashboard", methods=["GET"])
def dashboard():
    """Serve the interactive Library Circulation & Catalog Management Portal."""
    initial_stats = LibraryService.get_stats()
    initial_books = LibraryService.search_books()
    initial_users = LibraryService.list_users()
    initial_loans = LibraryService.list_loans()
    initial_reservations = LibraryService.list_reservations()
    initial_id_config = LibraryService.get_id_config()
    return render_template(
        "dashboard.html",
        stats=initial_stats,
        books=initial_books,
        users=initial_users,
        loans=initial_loans,
        reservations=initial_reservations,
        id_config=initial_id_config,
    )


@web_bp.route("/favicon.ico", methods=["GET"])
def favicon():
    """Serve an inline SVG icon so browsers do not log 404 favicon errors."""
    return Response(FAVICON_SVG, mimetype="image/svg+xml")
