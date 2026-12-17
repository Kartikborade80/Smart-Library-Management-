"""REST API endpoints for Books, Users, Loans, Reservations, Config, and Analytics."""

from datetime import datetime, timezone
import os
import platform
import socket
from typing import Any, Dict, Optional, Tuple

from flask import Blueprint, Response, jsonify, request

from app.services.library_service import LibraryService

api_bp = Blueprint("api", __name__)


def _get_json_dict() -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[Response, int]]]:
    """Safely parse a JSON object payload, returning a 400 JSON error on invalid input."""
    data = request.get_json(silent=True)
    if data is None:
        if request.data and request.data.strip():
            return None, (jsonify({"error": "Malformed JSON payload."}), 400)
        return {}, None
    if not isinstance(data, dict):
        return None, (jsonify({"error": "Request body must be a JSON object."}), 400)
    return data, None


def _parse_int_field(
    value: Any,
    field_name: str,
    default: Optional[int] = None,
) -> int:
    """Strictly parse integer parameters without accepting booleans or floats."""
    if value is None:
        if default is not None:
            return default
        raise ValueError(f"Field '{field_name}' must be an integer.")
    if isinstance(value, bool):
        raise ValueError(f"Field '{field_name}' must be an integer, not boolean.")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return int(value.strip())
        except ValueError as exc:
            raise ValueError(f"Field '{field_name}' must be a valid integer.") from exc
    raise ValueError(f"Field '{field_name}' must be a valid integer.")


@api_bp.route("/health", methods=["GET"])
def healthcheck():
    """Liveness and readiness endpoint for Kubernetes & Docker healthchecks."""
    storage_mode = (
        "persistent-json" if os.environ.get("LIBRARY_DATA_FILE", "").strip() else "in-memory"
    )
    return jsonify({
        "status": "UP",
        "service": "Enterprise Smart Library Management Platform",
        "version": "1.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "runtime": {
            "python": platform.python_version(),
            "hostname": socket.gethostname(),
            "storage": storage_mode,
        },
    }), 200


@api_bp.route("/stats", methods=["GET"])
def get_stats():
    """Return real-time circulation and inventory KPIs."""
    return jsonify(LibraryService.get_stats()), 200


@api_bp.route("/config/ids", methods=["GET"])
def get_id_config():
    """Return current auto-ID generation rules and live ID previews."""
    return jsonify(LibraryService.get_id_config()), 200


@api_bp.route("/config/ids", methods=["PUT", "PATCH"])
def update_id_config():
    """Update auto-ID generation configuration for Student/Faculty/Standard members."""
    data, err = _get_json_dict()
    if err:
        return err
    try:
        padding = None
        if "padding" in data and data["padding"] is not None:
            padding = _parse_int_field(data["padding"], field_name="padding")
        cfg = LibraryService.update_id_config(
            auto_generate=data.get("auto_generate"),
            student_prefix=data.get("student_prefix"),
            faculty_prefix=data.get("faculty_prefix"),
            standard_prefix=data.get("standard_prefix"),
            separator=data.get("separator"),
            padding=padding,
        )
        return jsonify({
            "message": "ID generation configuration updated",
            "config": cfg,
        }), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/users/next-id", methods=["GET"])
def get_next_member_id():
    """Preview the next auto-generated Member ID for a given membership role."""
    role = request.args.get("role", "Student")
    try:
        next_id = LibraryService.get_next_member_id(role=role)
        return jsonify({"role": role, "next_id": next_id}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/books/next-id", methods=["GET"])
def get_next_book_id():
    """Preview the next auto-generated Book ID."""
    return jsonify({"next_id": LibraryService.get_next_book_id()}), 200


@api_bp.route("/users", methods=["GET"])
def list_users():
    """List registered members with optional search, role, and status filters."""
    q = request.args.get("q", "")
    role = request.args.get("role", "")
    status = request.args.get("status", "")
    users = LibraryService.list_users(query=q, role=role, status=status)
    return jsonify({"count": len(users), "users": users}), 200


@api_bp.route("/users", methods=["POST"])
def register_user():
    """Register a new Student, Faculty, or Standard member (supports auto-generated ID)."""
    data, err = _get_json_dict()
    if err:
        return err
    try:
        has_explicit_id = "user_id" in data or "member_id" in data
        raw_id = data.get("user_id") if "user_id" in data else data.get("member_id")
        auto_id = bool(data.get("auto_id", False))
        if not has_explicit_id or (raw_id is None and data.get("auto_id") is not False):
            auto_id = True
        elif isinstance(raw_id, str) and raw_id == "" and data.get("auto_id") is True:
            auto_id = True

        name = data.get("name") if "name" in data else data.get("full_name")
        role = (
            data.get("role")
            if "role" in data
            else data.get("membership_type", "Student")
        )
        user = LibraryService.add_user(
            user_id=raw_id,
            name=name,
            email=data.get("email"),
            role=role,
            department=data.get("department", "General"),
            status=data.get("status", "Active"),
            join_date=data.get("join_date", ""),
            auto_generate_id=auto_id,
        )
        return jsonify({"message": "User registered successfully", "user": user}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/users/<user_id>", methods=["GET"])
def get_user(user_id):
    """Retrieve member details by user ID."""
    user = LibraryService.get_user(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(user), 200


@api_bp.route("/users/<user_id>", methods=["PUT", "PATCH"])
def update_user(user_id):
    """Update member profile, membership type, or status."""
    if not LibraryService.get_user(user_id):
        return jsonify({"error": f"User '{user_id}' not found."}), 404
    data, err = _get_json_dict()
    if err:
        return err
    try:
        name = data.get("name") if "name" in data else data.get("full_name")
        role = data.get("role") if "role" in data else data.get("membership_type")
        user = LibraryService.update_user(
            user_id=user_id,
            name=name,
            email=data.get("email"),
            role=role,
            department=data.get("department"),
            status=data.get("status"),
            join_date=data.get("join_date"),
        )
        return jsonify({"message": "User updated successfully", "user": user}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/users/<user_id>", methods=["DELETE"])
def delete_user(user_id):
    """Delete a member record when no active loans exist."""
    if not LibraryService.get_user(user_id):
        return jsonify({"error": f"User '{user_id}' not found."}), 404
    try:
        LibraryService.delete_user(user_id)
        return jsonify({"message": f"User '{user_id}' deleted successfully"}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/books", methods=["GET"])
def list_books():
    """Search and list catalog books."""
    q = request.args.get("q", "")
    category = request.args.get("category", "")
    availability = request.args.get("availability", "")
    books = LibraryService.search_books(q, category=category, availability=availability)
    return jsonify({"count": len(books), "books": books}), 200


@api_bp.route("/books", methods=["POST"])
def add_book():
    """Add a new book to the library catalog."""
    data, err = _get_json_dict()
    if err:
        return err
    try:
        total_copies = (
            _parse_int_field(data["total_copies"], field_name="total_copies")
            if "total_copies" in data
            else 1
        )
        available_copies = (
            _parse_int_field(data["available_copies"], field_name="available_copies")
            if "available_copies" in data and data["available_copies"] is not None
            else None
        )
        raw_book_id = data.get("book_id")
        if "book_id" not in data or (raw_book_id == "" and data.get("auto_id") is True):
            raw_book_id = None
        book = LibraryService.add_book(
            book_id=raw_book_id,
            title=data.get("title"),
            author=data.get("author"),
            isbn=data.get("isbn"),
            total_copies=total_copies,
            category=data.get("category", "General"),
            shelf_location=data.get("shelf_location", "Main Stack"),
            available_copies=available_copies,
        )
        return jsonify({"message": "Book added successfully", "book": book}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/books/<book_id>", methods=["GET"])
def get_book(book_id):
    """Retrieve a single book by ID."""
    book = LibraryService.get_book(book_id)
    if not book:
        return jsonify({"error": "Book not found"}), 404
    return jsonify(book), 200


@api_bp.route("/books/<book_id>", methods=["PUT", "PATCH"])
def update_book(book_id):
    """Update book metadata, total copies, or available copies."""
    if not LibraryService.get_book(book_id):
        return jsonify({"error": f"Book '{book_id}' not found in catalog."}), 404
    data, err = _get_json_dict()
    if err:
        return err
    try:
        total_copies = None
        if "total_copies" in data and data["total_copies"] is not None:
            total_copies = _parse_int_field(data["total_copies"], field_name="total_copies")
        available_copies = None
        if "available_copies" in data and data["available_copies"] is not None:
            available_copies = _parse_int_field(
                data["available_copies"], field_name="available_copies"
            )
        book = LibraryService.update_book(
            book_id=book_id,
            title=data.get("title"),
            author=data.get("author"),
            isbn=data.get("isbn"),
            total_copies=total_copies,
            category=data.get("category"),
            shelf_location=data.get("shelf_location"),
            available_copies=available_copies,
        )
        return jsonify({"message": "Book updated successfully", "book": book}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/books/<book_id>", methods=["DELETE"])
def delete_book(book_id):
    """Delete a book from catalog when no active tracked loans exist."""
    if not LibraryService.get_book(book_id):
        return jsonify({"error": f"Book '{book_id}' not found in catalog."}), 404
    force = request.args.get("force", "").strip().lower() in ("1", "true", "yes")
    try:
        LibraryService.delete_book(book_id, force=force)
        return jsonify({"message": f"Book '{book_id}' deleted successfully"}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/loans", methods=["GET"])
def list_loans():
    """List circulation loans filtered by status, user_id, or book_id."""
    status = request.args.get("status", "")
    user_id = request.args.get("user_id", "") or request.args.get("member_id", "")
    book_id = request.args.get("book_id", "")
    loans = LibraryService.list_loans(status=status, user_id=user_id, book_id=book_id)
    return jsonify({"count": len(loans), "loans": loans}), 200


@api_bp.route("/loans/<loan_id>/renew", methods=["POST"])
def renew_loan(loan_id):
    """Extend an active loan's due date by 7 days."""
    try:
        loan = LibraryService.renew_loan(loan_id)
        return jsonify({"message": "Loan renewed for 7 days", "loan": loan}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/borrow", methods=["POST"])
def borrow_book():
    """Check out a book for a registered member."""
    data, err = _get_json_dict()
    if err:
        return err
    try:
        user_id = data.get("user_id") if "user_id" in data else data.get("member_id")
        loan = LibraryService.borrow_book(
            user_id=user_id,
            book_id=data.get("book_id"),
        )
        return jsonify({"message": "Book checked out successfully", "loan": loan}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/return", methods=["POST"])
def return_book():
    """Return a borrowed book and update inventory."""
    data, err = _get_json_dict()
    if err:
        return err
    try:
        user_id = data.get("user_id") if "user_id" in data else data.get("member_id")
        loan = LibraryService.return_book(
            user_id=user_id,
            book_id=data.get("book_id"),
            loan_id=data.get("loan_id"),
        )
        return jsonify({"message": "Book returned successfully", "loan": loan}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/reservations", methods=["GET"])
def list_reservations():
    """List book holds/reservations."""
    status = request.args.get("status", "")
    reservations = LibraryService.list_reservations(status=status)
    return jsonify({"count": len(reservations), "reservations": reservations}), 200


@api_bp.route("/reservations", methods=["POST"])
def create_reservation():
    """Reserve a book for a registered member."""
    data, err = _get_json_dict()
    if err:
        return err
    try:
        user_id = data.get("user_id") if "user_id" in data else data.get("member_id")
        reservation = LibraryService.add_reservation(
            user_id=user_id,
            book_id=data.get("book_id"),
        )
        return jsonify({
            "message": "Book hold placed successfully",
            "reservation": reservation,
        }), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@api_bp.route("/reservations/<reservation_id>", methods=["DELETE"])
def cancel_reservation(reservation_id):
    """Cancel an active or pending reservation."""
    try:
        LibraryService.cancel_reservation(reservation_id)
        return jsonify({"message": f"Reservation '{reservation_id}' cancelled"}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
