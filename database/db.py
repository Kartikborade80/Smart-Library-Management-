"""Thread-safe in-memory database store seeded with exact library records."""

import json
import os
import re
import tempfile
import threading
from typing import Any, Dict, List


class Database:
    """Thread-safe in-memory database store for Enterprise Smart Library."""

    _instance = None
    _lock = threading.RLock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(Database, cls).__new__(cls)
                cls._instance._init_db()
            return cls._instance

    @property
    def lock(self) -> threading.RLock:
        """Expose re-entrant lock for atomic multi-step service operations."""
        return self._lock

    @staticmethod
    def default_id_config() -> Dict[str, Any]:
        """Return default auto-ID generation settings per membership role."""
        return {
            "auto_generate": True,
            "student_prefix": "STU",
            "faculty_prefix": "FAC",
            "standard_prefix": "STD",
            "separator": "-",
            "padding": 3,
        }

    def _init_db(self) -> None:
        self.users: Dict[str, Dict[str, Any]] = {}
        self.books: Dict[str, Dict[str, Any]] = {}
        self.loans: List[Dict[str, Any]] = []
        self.reservations: List[Dict[str, Any]] = []
        self.id_config: Dict[str, Any] = self.default_id_config()
        self._loan_counter: int = 0
        self._reservation_counter: int = 1
        self._data_file = os.environ.get("LIBRARY_DATA_FILE", "").strip()
        if self._data_file and os.path.exists(self._data_file):
            self._load_from_disk()
        else:
            self._seed_initial_data()

    def _seed_initial_data(self) -> None:
        self.id_config = self.default_id_config()

        # Members dataset
        self.users["M001"] = {
            "user_id": "M001",
            "name": "Aarav Kulkarni",
            "email": "aarav.kulkarni@example.edu",
            "role": "Student",
            "status": "Active",
            "join_date": "2026-12-17",
            "active_loans": 0,
            "max_quota": 3,
            "department": "AI & Data Science",
        }
        self.users["M002"] = {
            "user_id": "M002",
            "name": "Priya Deshmukh",
            "email": "priya.deshmukh@example.edu",
            "role": "Student",
            "status": "Active",
            "join_date": "2026-12-17",
            "active_loans": 0,
            "max_quota": 3,
            "department": "Computer Science",
        }
        self.users["M003"] = {
            "user_id": "M003",
            "name": "Dr. Rohan Patil",
            "email": "rohan.patil@example.edu",
            "role": "Faculty",
            "status": "Active",
            "join_date": "2026-12-17",
            "active_loans": 0,
            "max_quota": 5,
            "department": "AI & Data Science",
        }
        self.users["M004"] = {
            "user_id": "M004",
            "name": "Snehal Joshi",
            "email": "snehal.joshi@example.edu",
            "role": "Student",
            "status": "Active",
            "join_date": "2026-12-17",
            "active_loans": 0,
            "max_quota": 3,
            "department": "Information Technology",
        }
        self.users["M005"] = {
            "user_id": "M005",
            "name": "Vikram Shinde",
            "email": "vikram.shinde@example.edu",
            "role": "Student",
            "status": "Active",
            "join_date": "2026-12-17",
            "active_loans": 0,
            "max_quota": 3,
            "department": "Electronics",
        }
        self.users["M006"] = {
            "user_id": "M006",
            "name": "Prof. Ananya Nair",
            "email": "ananya.nair@example.edu",
            "role": "Faculty",
            "status": "Active",
            "join_date": "2026-12-17",
            "active_loans": 0,
            "max_quota": 5,
            "department": "General",
        }
        self.users["M007"] = {
            "user_id": "M007",
            "name": "Kabir Mehta",
            "email": "kabir.mehta@example.edu",
            "role": "Student",
            "status": "Active",
            "join_date": "2026-12-17",
            "active_loans": 0,
            "max_quota": 3,
            "department": "Mechanical",
        }
        self.users["M008"] = {
            "user_id": "M008",
            "name": "Riya Sawant",
            "email": "riya.sawant@example.edu",
            "role": "Student",
            "status": "Active",
            "join_date": "2026-12-17",
            "active_loans": 0,
            "max_quota": 3,
            "department": "AI & Data Science",
        }

        # Books dataset
        self.books["B001"] = {
            "book_id": "B001",
            "title": "Clean Code",
            "author": "Robert C. Martin",
            "isbn": "978-0132350884",
            "category": "Software Engineering",
            "total_copies": 4,
            "available_copies": 2,
            "shelf_location": "Main Stack",
        }
        self.books["B002"] = {
            "book_id": "B002",
            "title": "Designing Data-Intensive Applications",
            "author": "Martin Kleppmann",
            "isbn": "978-1449373320",
            "category": "Distributed Systems",
            "total_copies": 3,
            "available_copies": 1,
            "shelf_location": "Main Stack",
        }
        self.books["B003"] = {
            "book_id": "B003",
            "title": "Atomic Habits",
            "author": "James Clear",
            "isbn": "978-0735211292",
            "category": "Self-Improvement",
            "total_copies": 5,
            "available_copies": 4,
            "shelf_location": "Main Stack",
        }
        self.books["B004"] = {
            "book_id": "B004",
            "title": "The Pragmatic Programmer",
            "author": "Andrew Hunt & David Thomas",
            "isbn": "978-0135957059",
            "category": "Software Engineering",
            "total_copies": 2,
            "available_copies": 2,
            "shelf_location": "Main Stack",
        }
        self.books["B005"] = {
            "book_id": "B005",
            "title": "Sapiens: A Brief History of Humankind",
            "author": "Yuval Noah Harari",
            "isbn": "978-0062316097",
            "category": "History",
            "total_copies": 3,
            "available_copies": 0,
            "shelf_location": "Main Stack",
        }
        self.books["B006"] = {
            "book_id": "B006",
            "title": "Artificial Intelligence: A Modern Approach",
            "author": "Stuart Russell & Peter Norvig",
            "isbn": "978-0134610993",
            "category": "Artificial Intelligence",
            "total_copies": 5,
            "available_copies": 3,
            "shelf_location": "Shelf A1",
        }
        self.books["B007"] = {
            "book_id": "B007",
            "title": "Hands-On Machine Learning",
            "author": "Aurélien Géron",
            "isbn": "978-1098125974",
            "category": "Machine Learning",
            "total_copies": 6,
            "available_copies": 4,
            "shelf_location": "Shelf A1",
        }
        self.books["B008"] = {
            "book_id": "B008",
            "title": "Deep Learning",
            "author": "Ian Goodfellow & Yoshua Bengio",
            "isbn": "978-0262035613",
            "category": "Machine Learning",
            "total_copies": 4,
            "available_copies": 2,
            "shelf_location": "Shelf A2",
        }
        self.books["B009"] = {
            "book_id": "B009",
            "title": "Introduction to Algorithms",
            "author": "Thomas H. Cormen",
            "isbn": "978-0262046305",
            "category": "Computer Science",
            "total_copies": 4,
            "available_copies": 1,
            "shelf_location": "Main Stack",
        }
        self.books["B010"] = {
            "book_id": "B010",
            "title": "Python Crash Course",
            "author": "Eric Matthes",
            "isbn": "978-1718502703",
            "category": "Programming",
            "total_copies": 5,
            "available_copies": 5,
            "shelf_location": "Shelf B1",
        }
        self.books["B011"] = {
            "book_id": "B011",
            "title": "Clean Architecture",
            "author": "Robert C. Martin",
            "isbn": "978-0134494166",
            "category": "Software Engineering",
            "total_copies": 3,
            "available_copies": 2,
            "shelf_location": "Main Stack",
        }
        self.books["B012"] = {
            "book_id": "B012",
            "title": "The Pragmatic Programmer",
            "author": "David Thomas & Andrew Hunt",
            "isbn": "978-0135957059",
            "category": "Software Engineering",
            "total_copies": 3,
            "available_copies": 3,
            "shelf_location": "Main Stack",
        }
        self.books["B013"] = {
            "book_id": "B013",
            "title": "Database System Concepts",
            "author": "Abraham Silberschatz",
            "isbn": "978-0078022159",
            "category": "Databases",
            "total_copies": 3,
            "available_copies": 0,
            "shelf_location": "Shelf C1",
        }
        self.books["B014"] = {
            "book_id": "B014",
            "title": "Computer Networking: A Top-Down Approach",
            "author": "James Kurose & Keith Ross",
            "isbn": "978-0133594140",
            "category": "Networking",
            "total_copies": 5,
            "available_copies": 2,
            "shelf_location": "Shelf C2",
        }
        self.books["B015"] = {
            "book_id": "B015",
            "title": "The Web Application Hacker's Handbook",
            "author": "Dafydd Stuttard & Marcus Pinto",
            "isbn": "978-1118026472",
            "category": "Cybersecurity",
            "total_copies": 2,
            "available_copies": 1,
            "shelf_location": "Shelf D1",
        }
        self.books["B016"] = {
            "book_id": "B016",
            "title": "Deep Work",
            "author": "Cal Newport",
            "isbn": "978-1455586691",
            "category": "Self-Improvement",
            "total_copies": 4,
            "available_copies": 4,
            "shelf_location": "Main Stack",
        }
        self.books["B017"] = {
            "book_id": "B017",
            "title": "Zero to One",
            "author": "Peter Thiel",
            "isbn": "978-0804139298",
            "category": "Business & Startups",
            "total_copies": 4,
            "available_copies": 3,
            "shelf_location": "Shelf E1",
        }

        # Reservations dataset
        self.reservations.append({
            "reservation_id": "R001",
            "user_id": "M003",
            "book_id": "B005",
            "user_name": "Dr. Rohan Patil",
            "book_title": "Sapiens: A Brief History of Humankind",
            "reserved_at": "2026-12-12",
            "status": "Pending",
        })

        self._loan_counter = 0
        self._reservation_counter = 1

    def preview_next_member_id(self, role: str = "Student") -> str:
        """Compute the next non-colliding auto-generated member ID for a role."""
        with self._lock:
            role_key = f"{role.strip().lower()}_prefix"
            prefix = self.id_config.get(role_key) or self.id_config.get("student_prefix", "STU")
            sep = self.id_config.get("separator", "-")
            padding = int(self.id_config.get("padding", 3))
            pattern = re.compile(rf"^{re.escape(prefix)}{re.escape(sep)}(\d+)$")
            max_num = 0
            for uid in self.users:
                match = pattern.match(uid)
                if match:
                    max_num = max(max_num, int(match.group(1)))
            seq = max_num + 1
            while True:
                candidate = f"{prefix}{sep}{seq:0{padding}d}"
                if candidate not in self.users:
                    return candidate
                seq += 1

    def preview_next_book_id(self) -> str:
        """Compute the next non-colliding catalog Book ID (e.g. B018)."""
        with self._lock:
            pattern = re.compile(r"^B(\d+)$")
            max_num = 0
            for bid in self.books:
                match = pattern.match(bid)
                if match:
                    max_num = max(max_num, int(match.group(1)))
            seq = max_num + 1
            while True:
                candidate = f"B{seq:03d}"
                if candidate not in self.books:
                    return candidate
                seq += 1

    def next_loan_id(self) -> str:
        """Generate a unique sequential loan identifier under lock."""
        with self._lock:
            self._loan_counter += 1
            return f"L-{self._loan_counter:04d}"

    def next_reservation_id(self) -> str:
        """Generate a unique sequential reservation identifier under lock."""
        with self._lock:
            self._reservation_counter += 1
            return f"R{self._reservation_counter:03d}"

    def persist(self) -> None:
        """Persist current store state to disk when LIBRARY_DATA_FILE is configured."""
        data_file = os.environ.get("LIBRARY_DATA_FILE", "").strip()
        if not data_file:
            return
        with self._lock:
            parent = os.path.dirname(os.path.abspath(data_file))
            os.makedirs(parent, exist_ok=True)
            payload = {
                "users": self.users,
                "books": self.books,
                "loans": self.loans,
                "reservations": self.reservations,
                "id_config": self.id_config,
                "loan_counter": self._loan_counter,
                "reservation_counter": self._reservation_counter,
            }
            fd, tmp_path = tempfile.mkstemp(dir=parent, prefix=".libdb_", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(payload, fh, indent=2)
                os.replace(tmp_path, data_file)
            except OSError:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
                raise

    def _load_from_disk(self) -> None:
        try:
            with open(self._data_file, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            self.users = payload.get("users", {})
            self.books = payload.get("books", {})
            self.loans = payload.get("loans", [])
            self.reservations = payload.get("reservations", [])
            self.id_config = {
                **self.default_id_config(),
                **payload.get("id_config", {}),
            }
            self._loan_counter = int(payload.get("loan_counter", len(self.loans)))
            self._reservation_counter = int(
                payload.get("reservation_counter", len(self.reservations))
            )
        except (OSError, ValueError, TypeError):
            self._seed_initial_data()

    def reset(self) -> None:
        """Helper to restore clean seeded state during unit testing teardowns."""
        with self._lock:
            self.users.clear()
            self.books.clear()
            self.loans.clear()
            self.reservations.clear()
            self._seed_initial_data()
            self.persist()


db = Database()
