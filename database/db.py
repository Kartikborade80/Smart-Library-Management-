"""Thread-safe in-memory database store with seed data and optional persistence."""

import json
import os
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

    def _init_db(self) -> None:
        self.users: Dict[str, Dict[str, Any]] = {}
        self.books: Dict[str, Dict[str, Any]] = {}
        self.loans: List[Dict[str, Any]] = []
        self.reservations: List[Dict[str, Any]] = []
        self._loan_counter: int = 0
        self._reservation_counter: int = 0
        self._data_file = os.environ.get("LIBRARY_DATA_FILE", "").strip()
        if self._data_file and os.path.exists(self._data_file):
            self._load_from_disk()
        else:
            self._seed_initial_data()

    def _seed_initial_data(self) -> None:
        # Seed default test users (U101 and U102 match specification defaults)
        self.users["U101"] = {
            "user_id": "U101",
            "name": "Alice Johnson",
            "email": "alice@university.edu",
            "role": "Student",
            "active_loans": 0,
            "max_quota": 3,
            "department": "Computer Science",
        }
        self.users["U102"] = {
            "user_id": "U102",
            "name": "Dr. Robert Smith",
            "email": "robert.smith@university.edu",
            "role": "Faculty",
            "active_loans": 0,
            "max_quota": 5,
            "department": "Software Engineering",
        }
        self.users["U103"] = {
            "user_id": "U103",
            "name": "Maya Patel",
            "email": "maya.patel@university.edu",
            "role": "Student",
            "active_loans": 0,
            "max_quota": 3,
            "department": "Data Science",
        }
        self.users["U104"] = {
            "user_id": "U104",
            "name": "Prof. Alan Vance",
            "email": "alan.vance@university.edu",
            "role": "Faculty",
            "active_loans": 0,
            "max_quota": 5,
            "department": "Mathematics",
        }
        self.users["U105"] = {
            "user_id": "U105",
            "name": "Daniel Brooks",
            "email": "daniel.brooks@university.edu",
            "role": "Student",
            "active_loans": 0,
            "max_quota": 3,
            "department": "Literature & Humanities",
        }

        # Seed diverse library catalog (B001 and B002 match specification defaults)
        self.books["B001"] = {
            "book_id": "B001",
            "title": "Cloud Native DevOps Architecture",
            "author": "Linus Torvalds",
            "isbn": "978-0134685991",
            "total_copies": 5,
            "available_copies": 5,
            "category": "Computer Science",
            "shelf_location": "CS-101",
        }
        self.books["B002"] = {
            "book_id": "B002",
            "title": "Continuous Delivery Principles",
            "author": "Jez Humble & David Farley",
            "isbn": "978-0321601919",
            "total_copies": 3,
            "available_copies": 3,
            "category": "Software Engineering",
            "shelf_location": "SE-104",
        }
        self.books["B003"] = {
            "book_id": "B003",
            "title": "Designing Data-Intensive Applications",
            "author": "Martin Kleppmann",
            "isbn": "978-1449373320",
            "total_copies": 4,
            "available_copies": 4,
            "category": "Data & Systems",
            "shelf_location": "DS-201",
        }
        self.books["B004"] = {
            "book_id": "B004",
            "title": "Introduction to Algorithms",
            "author": "Thomas H. Cormen",
            "isbn": "978-0262046305",
            "total_copies": 4,
            "available_copies": 4,
            "category": "Computer Science",
            "shelf_location": "CS-110",
        }
        self.books["B005"] = {
            "book_id": "B005",
            "title": "Linear Algebra Done Right",
            "author": "Sheldon Axler",
            "isbn": "978-3031410253",
            "total_copies": 3,
            "available_copies": 3,
            "category": "Mathematics",
            "shelf_location": "MA-302",
        }
        self.books["B006"] = {
            "book_id": "B006",
            "title": "Clean Architecture",
            "author": "Robert C. Martin",
            "isbn": "978-0134494166",
            "total_copies": 4,
            "available_copies": 4,
            "category": "Software Engineering",
            "shelf_location": "SE-112",
        }
        self.books["B007"] = {
            "book_id": "B007",
            "title": "A Brief History of Time",
            "author": "Stephen Hawking",
            "isbn": "978-0553380163",
            "total_copies": 3,
            "available_copies": 3,
            "category": "Physics & Science",
            "shelf_location": "SC-214",
        }
        self.books["B008"] = {
            "book_id": "B008",
            "title": "Thinking, Fast and Slow",
            "author": "Daniel Kahneman",
            "isbn": "978-0374533557",
            "total_copies": 2,
            "available_copies": 2,
            "category": "Economics & Psychology",
            "shelf_location": "EC-118",
        }
        self.books["B009"] = {
            "book_id": "B009",
            "title": "1984",
            "author": "George Orwell",
            "isbn": "978-0451524935",
            "total_copies": 5,
            "available_copies": 5,
            "category": "Literature",
            "shelf_location": "LT-405",
        }
        self.books["B010"] = {
            "book_id": "B010",
            "title": "Sapiens: A Brief History of Humankind",
            "author": "Yuval Noah Harari",
            "isbn": "978-0062316110",
            "total_copies": 3,
            "available_copies": 3,
            "category": "History",
            "shelf_location": "HS-220",
        }
        self._loan_counter = 0
        self._reservation_counter = 0

    def next_loan_id(self) -> str:
        """Generate a unique sequential loan identifier under lock."""
        with self._lock:
            self._loan_counter += 1
            return f"L-{self._loan_counter:04d}"

    def next_reservation_id(self) -> str:
        """Generate a unique sequential reservation identifier under lock."""
        with self._lock:
            self._reservation_counter += 1
            return f"R-{self._reservation_counter:04d}"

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
