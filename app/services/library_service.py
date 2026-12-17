"""Core business logic and circulation state rules for Enterprise Smart Library."""

from datetime import datetime, timedelta, timezone
import re
from typing import Any, Dict, List, Optional

from app.models.book import Book
from app.models.user import ROLE_LOAN_DAYS, ROLE_QUOTAS, User
from database.db import db

DAILY_OVERDUE_FINE_USD = 1.0
MAX_LOAN_RENEWALS = 2
RENEWAL_EXTENSION_DAYS = 7
PREFIX_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,10}$")


class LibraryService:
    """Encapsulates enterprise business rules for the library system."""

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
        if not ts:
            return None
        parsed = datetime.fromisoformat(ts)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed

    @classmethod
    def _enrich_loan(cls, loan: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Any]:
        """Return a copy of a loan record with computed overdue and fine metadata."""
        record = dict(loan)
        ref_time = now or cls._utc_now()
        due_dt = cls._parse_iso(record.get("due_at"))
        is_overdue = False
        overdue_days = 0

        if due_dt is not None:
            if record.get("status") == "RETURNED":
                ret_dt = cls._parse_iso(record.get("returned_at")) or ref_time
                delta_days = (ret_dt - due_dt).days
            else:
                delta_days = (ref_time - due_dt).days
            if delta_days > 0:
                is_overdue = True
                overdue_days = delta_days

        book = db.books.get(record.get("book_id", ""))
        user = db.users.get(record.get("user_id", ""))
        record.setdefault("book_title", book["title"] if book else record.get("book_id"))
        record.setdefault("user_name", user["name"] if user else record.get("user_id"))
        record.setdefault("renewals", 0)
        record["is_overdue"] = is_overdue
        record["overdue_days"] = overdue_days
        record["fine_amount"] = round(overdue_days * DAILY_OVERDUE_FINE_USD, 2)
        return record

    @classmethod
    def _promote_next_reservation(cls, book_id: str, now: datetime) -> None:
        """Promote the oldest Pending/Waiting hold for a book to Ready."""
        for res in db.reservations:
            if res["book_id"] == book_id and res["status"].upper() in ("PENDING", "WAITING"):
                res["status"] = "Ready"
                res["ready_at"] = now.strftime("%Y-%m-%d")
                break

    @staticmethod
    def get_id_config() -> Dict[str, Any]:
        """Return current auto-ID generation configuration and sample previews."""
        with db.lock:
            cfg = dict(db.id_config)
            cfg["previews"] = {
                "Student": db.preview_next_member_id("Student"),
                "Faculty": db.preview_next_member_id("Faculty"),
                "Standard": db.preview_next_member_id("Standard"),
                "Book": db.preview_next_book_id(),
            }
            return cfg

    @classmethod
    def update_id_config(
        cls,
        auto_generate: Optional[bool] = None,
        student_prefix: Optional[str] = None,
        faculty_prefix: Optional[str] = None,
        standard_prefix: Optional[str] = None,
        separator: Optional[str] = None,
        padding: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Validate and update member auto-ID generation rules."""
        with db.lock:
            new_cfg = dict(db.id_config)
            if auto_generate is not None:
                if not isinstance(auto_generate, bool):
                    raise ValueError("'auto_generate' must be a boolean.")
                new_cfg["auto_generate"] = auto_generate

            for key, raw in (
                ("student_prefix", student_prefix),
                ("faculty_prefix", faculty_prefix),
                ("standard_prefix", standard_prefix),
            ):
                if raw is not None:
                    cleaned = raw.strip().upper() if isinstance(raw, str) else ""
                    if not PREFIX_PATTERN.match(cleaned):
                        raise ValueError(
                            f"Invalid {key}: must be 1-10 alphanumeric, '-' or '_' characters."
                        )
                    new_cfg[key] = cleaned

            if separator is not None:
                if not isinstance(separator, str) or separator not in ("", "-", "_"):
                    raise ValueError("Separator must be '-', '_', or empty string.")
                new_cfg["separator"] = separator

            if padding is not None:
                if (
                    isinstance(padding, bool)
                    or not isinstance(padding, int)
                    or not (2 <= padding <= 6)
                ):
                    raise ValueError("Digit padding must be an integer between 2 and 6.")
                new_cfg["padding"] = padding

            db.id_config = new_cfg
            db.persist()
            return cls.get_id_config()

    @staticmethod
    def get_next_member_id(role: str = "Student") -> str:
        """Return the next auto-generated member ID for the given role."""
        normalized_role = User._normalize_role(role)
        return db.preview_next_member_id(normalized_role)

    @staticmethod
    def get_next_book_id() -> str:
        """Return the next auto-generated Book ID."""
        return db.preview_next_book_id()

    @staticmethod
    def add_user(
        user_id: Optional[str],
        name: str,
        email: str,
        role: str = "Student",
        department: str = "General",
        status: str = "Active",
        join_date: str = "",
        auto_generate_id: bool = False,
    ) -> Dict[str, Any]:
        """Validate and register a new library member (auto-generating ID if requested)."""
        normalized_role = User._normalize_role(role)
        with db.lock:
            resolved_id = user_id
            if auto_generate_id or user_id is None:
                resolved_id = db.preview_next_member_id(normalized_role)

            user = User(
                user_id=resolved_id,
                name=name,
                email=email,
                role=normalized_role,
                status=status,
                join_date=join_date,
                department=department,
            )
            if user.user_id in db.users:
                raise ValueError(f"User with ID '{user.user_id}' already exists.")
            user_record = user.to_dict()
            db.users[user.user_id] = user_record
            db.persist()
            return dict(user_record)

    @staticmethod
    def get_user(user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user record by ID."""
        if not isinstance(user_id, str) or not user_id.strip():
            return None
        with db.lock:
            user = db.users.get(user_id.strip())
            return dict(user) if user else None

    @staticmethod
    def update_user(
        user_id: str,
        name: Optional[str] = None,
        email: Optional[str] = None,
        role: Optional[str] = None,
        department: Optional[str] = None,
        status: Optional[str] = None,
        join_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update member details while respecting active borrowing quota constraints."""
        cleaned_id = user_id.strip() if isinstance(user_id, str) else ""
        with db.lock:
            existing = db.users.get(cleaned_id)
            if not existing:
                raise ValueError(f"User '{cleaned_id}' not found.")

            updated = User(
                user_id=existing["user_id"],
                name=existing["name"] if name is None else name,
                email=existing["email"] if email is None else email,
                role=existing["role"] if role is None else role,
                active_loans=existing["active_loans"],
                status=existing.get("status", "Active") if status is None else status,
                join_date=existing.get("join_date", "") if join_date is None else join_date,
                department=(
                    existing.get("department", "General")
                    if department is None
                    else department
                ),
            )
            if updated.active_loans > updated.max_quota:
                raise ValueError(
                    f"Cannot change role to {updated.role}: member has "
                    f"{updated.active_loans} active loans exceeding limit {updated.max_quota}."
                )
            record = updated.to_dict()
            db.users[cleaned_id] = record
            db.persist()
            return dict(record)

    @staticmethod
    def list_users(
        query: str = "",
        role: str = "",
        status: str = "",
    ) -> List[Dict[str, Any]]:
        """List registered members with optional search, role, and status filters."""
        q = (query or "").lower().strip()
        role_filter = (role or "").strip().lower()
        status_filter = (status or "").strip().lower()
        with db.lock:
            results = []
            for user in db.users.values():
                if role_filter and user["role"].lower() != role_filter:
                    continue
                if status_filter and user.get("status", "Active").lower() != status_filter:
                    continue
                if q and not (
                    q in user["user_id"].lower()
                    or q in user["name"].lower()
                    or q in user["email"].lower()
                    or q in user.get("department", "").lower()
                    or q in user.get("status", "").lower()
                ):
                    continue
                record = dict(user)
                record.setdefault("max_quota", ROLE_QUOTAS.get(record["role"], 3))
                record.setdefault("status", "Active")
                record.setdefault("join_date", "")
                record.setdefault("department", "General")
                results.append(record)
            return results

    @staticmethod
    def delete_user(user_id: str) -> bool:
        """Delete a member if they have no active book loans."""
        cleaned_id = user_id.strip() if isinstance(user_id, str) else ""
        with db.lock:
            user = db.users.get(cleaned_id)
            if not user:
                raise ValueError(f"User '{cleaned_id}' not found.")
            if user["active_loans"] > 0:
                raise ValueError(
                    f"Cannot delete user '{cleaned_id}' with active book loans."
                )
            del db.users[cleaned_id]
            db.reservations = [
                r for r in db.reservations if r.get("user_id") != cleaned_id
            ]
            db.persist()
            return True

    @staticmethod
    def add_book(
        book_id: Optional[str],
        title: str,
        author: str,
        isbn: str,
        total_copies: int = 1,
        category: str = "General",
        shelf_location: str = "Main Stack",
        available_copies: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Validate and add a new book title to the catalog."""
        with db.lock:
            resolved_id = db.preview_next_book_id() if book_id is None else book_id
            book = Book(
                book_id=resolved_id,
                title=title,
                author=author,
                isbn=isbn,
                total_copies=total_copies,
                available_copies=available_copies,
                category=category,
                shelf_location=shelf_location,
            )
            if book.book_id in db.books:
                raise ValueError(f"Book with ID '{book.book_id}' already exists.")
            book_record = book.to_dict()
            db.books[book.book_id] = book_record
            db.persist()
            return dict(book_record)

    @staticmethod
    def get_book(book_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a catalog book by ID."""
        if not isinstance(book_id, str) or not book_id.strip():
            return None
        with db.lock:
            book = db.books.get(book_id.strip())
            return dict(book) if book else None

    @classmethod
    def update_book(
        cls,
        book_id: str,
        title: Optional[str] = None,
        author: Optional[str] = None,
        isbn: Optional[str] = None,
        total_copies: Optional[int] = None,
        category: Optional[str] = None,
        shelf_location: Optional[str] = None,
        available_copies: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Update book metadata, total stock, or available copies safely."""
        cleaned_id = book_id.strip() if isinstance(book_id, str) else ""
        with db.lock:
            existing = db.books.get(cleaned_id)
            if not existing:
                raise ValueError(f"Book '{cleaned_id}' not found in catalog.")

            loaned_out = existing["total_copies"] - existing["available_copies"]
            new_total = existing["total_copies"] if total_copies is None else total_copies
            if isinstance(new_total, bool) or not isinstance(new_total, int):
                raise ValueError("Total copies must be an integer.")
            if new_total < 1:
                raise ValueError("Total copies must be at least 1.")

            if available_copies is not None:
                if isinstance(available_copies, bool) or not isinstance(available_copies, int):
                    raise ValueError("Available copies must be an integer.")
                if available_copies < 0 or available_copies > new_total:
                    raise ValueError(
                        f"Available copies must be between 0 and total copies ({new_total})."
                    )
                new_available = available_copies
            else:
                if new_total < loaned_out:
                    raise ValueError(
                        f"Cannot reduce total copies below {loaned_out} currently loaned copies."
                    )
                new_available = new_total - loaned_out

            updated = Book(
                book_id=existing["book_id"],
                title=existing["title"] if title is None else title,
                author=existing["author"] if author is None else author,
                isbn=existing["isbn"] if isbn is None else isbn,
                total_copies=new_total,
                available_copies=new_available,
                category=(
                    existing.get("category", "General") if category is None else category
                ),
                shelf_location=(
                    existing.get("shelf_location", "Main Stack")
                    if shelf_location is None
                    else shelf_location
                ),
            )
            record = updated.to_dict()
            db.books[cleaned_id] = record
            if existing["available_copies"] == 0 and new_available > 0:
                cls._promote_next_reservation(cleaned_id, cls._utc_now())
            db.persist()
            return dict(record)

    @staticmethod
    def delete_book(book_id: str, force: bool = False) -> bool:
        """Remove a book from catalog; blocks active tracked loans cleanly."""
        cleaned_id = book_id.strip() if isinstance(book_id, str) else ""
        with db.lock:
            book = db.books.get(cleaned_id)
            if not book:
                raise ValueError(f"Book '{cleaned_id}' not found in catalog.")
            active_tracked = sum(
                1
                for loan in db.loans
                if loan["book_id"] == cleaned_id and loan["status"] == "ACTIVE"
            )
            if active_tracked > 0:
                raise ValueError(
                    f"Cannot delete book '{cleaned_id}' while {active_tracked} "
                    f"active loan(s) are checked out."
                )
            if not force and book["available_copies"] < book["total_copies"]:
                raise ValueError(
                    f"Cannot delete book '{cleaned_id}' while copies are checked out."
                )
            del db.books[cleaned_id]
            db.reservations = [
                r for r in db.reservations if r.get("book_id") != cleaned_id
            ]
            db.persist()
            return True

    @staticmethod
    def search_books(
        query: str = "",
        category: str = "",
        availability: str = "",
    ) -> List[Dict[str, Any]]:
        """Search books by title, author, ISBN, or ID with optional filters."""
        q = (query or "").lower().strip()
        cat_filter = (category or "").lower().strip()
        avail_filter = (availability or "").lower().strip()

        with db.lock:
            books = []
            for b in db.books.values():
                if cat_filter and b.get("category", "General").lower() != cat_filter:
                    continue
                if avail_filter == "available" and b["available_copies"] <= 0:
                    continue
                if avail_filter == "out_of_stock" and b["available_copies"] > 0:
                    continue
                if avail_filter == "low" and not (0 < b["available_copies"] <= 2):
                    continue
                if q and not (
                    q in b["title"].lower()
                    or q in b["author"].lower()
                    or q in b["isbn"].lower()
                    or q in b["book_id"].lower()
                    or q in b.get("category", "").lower()
                ):
                    continue
                books.append(dict(b))
            return books

    @classmethod
    def borrow_book(cls, user_id: str, book_id: str) -> Dict[str, Any]:
        """Check out a copy of a book to an Active member under quota rules."""
        uid = user_id.strip() if isinstance(user_id, str) else ""
        bid = book_id.strip() if isinstance(book_id, str) else ""
        with db.lock:
            user = db.users.get(uid)
            if not user:
                raise ValueError(f"User '{uid}' not registered.")
            if user.get("status", "Active").lower() == "suspended":
                raise ValueError(
                    f"Member '{uid}' is currently suspended and cannot borrow books."
                )
            book = db.books.get(bid)
            if not book:
                raise ValueError(f"Book '{bid}' not found in catalog.")

            max_quota = ROLE_QUOTAS.get(user["role"], 3)
            if user["active_loans"] >= max_quota:
                raise ValueError(f"User loan quota exceeded (Max: {max_quota}).")
            if book["available_copies"] <= 0:
                raise ValueError(f"Book '{book['title']}' is currently out of stock.")

            now = cls._utc_now()
            loan_days = ROLE_LOAN_DAYS.get(user["role"], 14)
            due_at = (now + timedelta(days=loan_days)).isoformat()

            book["available_copies"] -= 1
            user["active_loans"] += 1
            loan_record = {
                "loan_id": db.next_loan_id(),
                "user_id": uid,
                "book_id": bid,
                "user_name": user["name"],
                "book_title": book["title"],
                "borrowed_at": now.isoformat(),
                "due_at": due_at,
                "renewals": 0,
                "status": "ACTIVE",
            }
            db.loans.append(loan_record)

            for res in db.reservations:
                if (
                    res["user_id"] == uid
                    and res["book_id"] == bid
                    and res["status"].upper() in ("PENDING", "WAITING", "READY")
                ):
                    res["status"] = "Fulfilled"
                    res["fulfilled_at"] = now.strftime("%Y-%m-%d")
                    break

            db.persist()
            return cls._enrich_loan(loan_record, now=now)

    @classmethod
    def renew_loan(cls, loan_id: str) -> Dict[str, Any]:
        """Extend the due date of an active, non-overdue loan by 7 days."""
        lid = loan_id.strip() if isinstance(loan_id, str) else ""
        with db.lock:
            target = next((loan for loan in db.loans if loan["loan_id"] == lid), None)
            if not target:
                raise ValueError(f"Loan '{lid}' not found.")
            if target["status"] != "ACTIVE":
                raise ValueError(f"Loan '{lid}' is already returned.")

            now = cls._utc_now()
            enriched = cls._enrich_loan(target, now=now)
            if enriched["is_overdue"]:
                raise ValueError(
                    f"Loan '{lid}' is overdue and must be returned rather than renewed."
                )

            renewals = int(target.get("renewals", 0))
            if renewals >= MAX_LOAN_RENEWALS:
                raise ValueError(
                    f"Maximum renewal limit ({MAX_LOAN_RENEWALS}) reached for loan '{lid}'."
                )

            due_dt = cls._parse_iso(target.get("due_at")) or now
            target["due_at"] = (due_dt + timedelta(days=RENEWAL_EXTENSION_DAYS)).isoformat()
            target["renewals"] = renewals + 1
            db.persist()
            return cls._enrich_loan(target, now=now)

    @classmethod
    def return_book(
        cls,
        user_id: str,
        book_id: str,
        loan_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return an active loan and restore catalog inventory atomically."""
        uid = user_id.strip() if isinstance(user_id, str) else ""
        bid = book_id.strip() if isinstance(book_id, str) else ""
        lid = loan_id.strip() if isinstance(loan_id, str) else None

        with db.lock:
            user = db.users.get(uid)
            book = db.books.get(bid)
            if not user or not book:
                raise ValueError("Invalid user or book ID.")

            active_loan = None
            for loan in db.loans:
                if loan["status"] != "ACTIVE":
                    continue
                if lid and loan["loan_id"] != lid:
                    continue
                if loan["user_id"] == uid and loan["book_id"] == bid:
                    active_loan = loan
                    break

            if not active_loan:
                raise ValueError(
                    f"No active loan found for user '{uid}' and book '{bid}'."
                )

            now = cls._utc_now()
            active_loan["status"] = "RETURNED"
            active_loan["returned_at"] = now.isoformat()
            enriched = cls._enrich_loan(active_loan, now=now)
            active_loan["is_overdue"] = enriched["is_overdue"]
            active_loan["overdue_days"] = enriched["overdue_days"]
            active_loan["fine_amount"] = enriched["fine_amount"]

            if book["available_copies"] < book["total_copies"]:
                book["available_copies"] += 1
            if user["active_loans"] > 0:
                user["active_loans"] -= 1

            cls._promote_next_reservation(bid, now)
            db.persist()
            return enriched

    @classmethod
    def list_loans(
        cls,
        status: str = "",
        user_id: str = "",
        book_id: str = "",
    ) -> List[Dict[str, Any]]:
        """Return circulation history filtered by status, user_id, or book_id."""
        status_filter = (status or "").strip().upper()
        uid_filter = (user_id or "").strip()
        bid_filter = (book_id or "").strip()
        now = cls._utc_now()

        with db.lock:
            loans = []
            for loan in reversed(db.loans):
                if uid_filter and loan["user_id"] != uid_filter:
                    continue
                if bid_filter and loan["book_id"] != bid_filter:
                    continue
                enriched = cls._enrich_loan(loan, now=now)
                if status_filter == "OVERDUE":
                    if enriched["status"] != "ACTIVE" or not enriched["is_overdue"]:
                        continue
                elif status_filter and enriched["status"] != status_filter:
                    continue
                loans.append(enriched)
            return loans

    @classmethod
    def add_reservation(cls, user_id: str, book_id: str) -> Dict[str, Any]:
        """Place a member hold on a book when copies are unavailable or requested."""
        uid = user_id.strip() if isinstance(user_id, str) else ""
        bid = book_id.strip() if isinstance(book_id, str) else ""
        with db.lock:
            user = db.users.get(uid)
            if not user:
                raise ValueError(f"User '{uid}' not registered.")
            if user.get("status", "Active").lower() == "suspended":
                raise ValueError(
                    f"Member '{uid}' is suspended and cannot place reservations."
                )
            book = db.books.get(bid)
            if not book:
                raise ValueError(f"Book '{bid}' not found in catalog.")

            already = any(
                r["user_id"] == uid
                and r["book_id"] == bid
                and r["status"].upper() in ("PENDING", "WAITING", "READY")
                for r in db.reservations
            )
            if already:
                raise ValueError(
                    f"Member '{user['name']}' already holds an active reservation "
                    f"for '{book['title']}'."
                )

            now = cls._utc_now()
            initial_status = "Ready" if book["available_copies"] > 0 else "Pending"
            record = {
                "reservation_id": db.next_reservation_id(),
                "user_id": uid,
                "book_id": bid,
                "user_name": user["name"],
                "book_title": book["title"],
                "reserved_at": now.strftime("%Y-%m-%d"),
                "status": initial_status,
            }
            db.reservations.append(record)
            db.persist()
            return dict(record)

    @staticmethod
    def list_reservations(status: str = "") -> List[Dict[str, Any]]:
        """List book holds/reservations ordered newest first."""
        status_filter = (status or "").strip().upper()
        with db.lock:
            items = []
            for res in reversed(db.reservations):
                if status_filter and res["status"].upper() != status_filter:
                    continue
                record = dict(res)
                book = db.books.get(record["book_id"])
                user = db.users.get(record["user_id"])
                record["book_title"] = (
                    book["title"] if book else record.get("book_title", record["book_id"])
                )
                record["user_name"] = (
                    user["name"] if user else record.get("user_name", record["user_id"])
                )
                record["available_copies"] = book["available_copies"] if book else 0
                items.append(record)
            return items

    @staticmethod
    def cancel_reservation(reservation_id: str) -> bool:
        """Cancel an existing reservation."""
        rid = reservation_id.strip() if isinstance(reservation_id, str) else ""
        with db.lock:
            for idx, res in enumerate(db.reservations):
                if res["reservation_id"] == rid:
                    del db.reservations[idx]
                    db.persist()
                    return True
            raise ValueError(f"Reservation '{rid}' not found.")

    @classmethod
    def get_stats(cls) -> Dict[str, Any]:
        """Compute live operational statistics for the library dashboard."""
        now = cls._utc_now()
        with db.lock:
            total_titles = len(db.books)
            total_copies = sum(b["total_copies"] for b in db.books.values())
            available_copies = sum(b["available_copies"] for b in db.books.values())
            checked_out_copies = total_copies - available_copies
            out_of_stock_titles = sum(
                1 for b in db.books.values() if b["available_copies"] <= 0
            )

            total_users = len(db.users)
            student_count = sum(1 for u in db.users.values() if u["role"] == "Student")
            faculty_count = sum(1 for u in db.users.values() if u["role"] == "Faculty")
            standard_count = sum(1 for u in db.users.values() if u["role"] == "Standard")
            suspended_count = sum(
                1 for u in db.users.values() if u.get("status", "Active") == "Suspended"
            )

            active_loans = 0
            returned_loans = 0
            overdue_loans = 0
            total_fines = 0.0
            borrow_counts: Dict[str, int] = {}
            for loan in db.loans:
                bid = loan["book_id"]
                borrow_counts[bid] = borrow_counts.get(bid, 0) + 1
                enriched = cls._enrich_loan(loan, now=now)
                if enriched["status"] == "ACTIVE":
                    active_loans += 1
                    if enriched["is_overdue"]:
                        overdue_loans += 1
                elif enriched["status"] == "RETURNED":
                    returned_loans += 1
                total_fines += enriched["fine_amount"]

            top_books = []
            for bid, count in sorted(borrow_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
                book = db.books.get(bid)
                if book:
                    top_books.append({
                        "book_id": bid,
                        "title": book["title"],
                        "author": book["author"],
                        "borrow_count": count,
                        "available_copies": book["available_copies"],
                        "total_copies": book["total_copies"],
                    })

            active_reservations = sum(
                1
                for r in db.reservations
                if r["status"].upper() in ("PENDING", "WAITING", "READY")
            )

            categories: Dict[str, Dict[str, int]] = {}
            for b in db.books.values():
                cat = b.get("category", "General")
                entry = categories.setdefault(cat, {"titles": 0, "copies": 0, "available": 0})
                entry["titles"] += 1
                entry["copies"] += b["total_copies"]
                entry["available"] += b["available_copies"]

            utilization_pct = (
                round((checked_out_copies / total_copies) * 100, 1)
                if total_copies > 0
                else 0.0
            )

            return {
                "total_titles": total_titles,
                "total_copies": total_copies,
                "available_copies": available_copies,
                "checked_out_copies": checked_out_copies,
                "out_of_stock_titles": out_of_stock_titles,
                "utilization_pct": utilization_pct,
                "total_users": total_users,
                "student_count": student_count,
                "faculty_count": faculty_count,
                "standard_count": standard_count,
                "suspended_count": suspended_count,
                "active_loans": active_loans,
                "returned_loans": returned_loans,
                "overdue_loans": overdue_loans,
                "total_loans": len(db.loans),
                "active_reservations": active_reservations,
                "total_fines_usd": round(total_fines, 2),
                "categories": categories,
                "top_books": top_books,
            }
