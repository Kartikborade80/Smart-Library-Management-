# Enterprise Smart Library Management Platform

A production-ready, containerized Flask web application and REST API for library catalog administration, patron quota governance, and circulation tracking, complete with an interactive Web UI, Pytest suite, Flake8 quality gates, Docker containerization, Declarative Jenkins CI/CD, and Kubernetes orchestration manifests.

---

## Architecture & Directory Layout

```text
smart-library-management/
├── app/
│   ├── __init__.py              # Flask Application Factory & JSON error handlers
│   ├── routes/
│   │   ├── __init__.py          # Web UI blueprint serving the dashboard
│   │   └── api.py               # REST API endpoints (/api/*)
│   ├── services/
│   │   ├── __init__.py
│   │   └── library_service.py   # Thread-safe core business logic & loan rules
│   ├── models/
│   │   ├── __init__.py
│   │   ├── book.py              # Book dataclass & schema validation
│   │   └── user.py              # User dataclass, role quotas & loan windows
│   └── templates/               # Web UI HTML/Jinja2 dashboard & partials
├── database/
│   ├── __init__.py
│   └── db.py                    # Thread-safe singleton store with seeds & optional persistence
├── tests/
│   ├── __init__.py
│   ├── test_user_service.py     # Unit tests for patron management & quotas
│   ├── test_book_service.py     # Unit tests for catalog CRUD, search & stock rules
│   ├── test_borrow_return.py    # Checkout/return lifecycle, overdue fines & concurrency
│   └── test_api_endpoints.py    # HTTP integration tests for REST API and Web UI
├── k8s/
│   ├── deployment.yaml          # Kubernetes Deployment (3 replicas, rolling updates, probes)
│   └── service.yaml             # Kubernetes NodePort Service (port 30080, ClientIP affinity)
├── Jenkinsfile                  # Declarative multi-stage CI/CD pipeline
├── Dockerfile                   # Multi-layer non-root Python 3.11 + Gunicorn image
├── .dockerignore                # Container build exclusions
├── requirements.txt             # Pinned Python 3.11 dependencies
├── run.py                       # Application launcher / WSGI entry point
├── .gitignore                   # Version control exclusions
└── README.md                    # Documentation & AWS EC2 Ubuntu deployment guide
```

---

## Key Features & Engineering Improvements

- **Interactive Web Dashboard (`/`)**:
  - **Circulation Desk**: Fast patron checkout/return workbench with live visual quota meters (`Student`: max 3 books / 14 days, `Faculty`: max 5 books / 30 days) and real-time KPIs.
  - **Book Catalog**: Search by title, author, ISBN, or ID; filter by category and stock status; switch between Table and Shelf Card views; add, edit copies, or remove titles safely.
  - **Patrons & Quotas**: View student/faculty entitlements, inspect active loans per patron, return books inline, or register new members.
  - **Circulation Ledger & CSV Export**: Track active, overdue (with calculated daily fines), and returned transactions with one-click CSV export.
  - **System & API Console**: Live `/api/health` diagnostics, interactive endpoint tester, and session API audit stream.
- **Thread-Safe Backend & Production WSGI**:
  - Re-entrant locking (`threading.RLock`) guards all inventory mutations, quota checks, and sequential `loan_id` generation.
  - Optional JSON persistence via `LIBRARY_DATA_FILE` (e.g., `/app/data/library.json`) for single-node AWS EC2 deployments while keeping in-memory defaults for isolated tests.
  - Production container launches via `gunicorn` (`--workers 1 --threads 4`) rather than the Flask development server.

---

## REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service liveness/readiness & runtime metadata |
| `GET` | `/api/stats` | Inventory, circulation, and category utilization metrics |
| `GET` | `/api/books` | List/search books (`?q=`, `?category=`, `?availability=`) |
| `POST` | `/api/books` | Register a new book title |
| `GET` | `/api/books/<book_id>` | Retrieve book details |
| `PUT` | `/api/books/<book_id>` | Update book metadata or copy count |
| `DELETE` | `/api/books/<book_id>` | Remove a book (blocked if copies are checked out) |
| `GET` | `/api/users` | List/filter patrons (`?q=`, `?role=`) |
| `POST` | `/api/users` | Register a Student or Faculty patron |
| `GET` | `/api/users/<user_id>` | Retrieve patron details |
| `DELETE` | `/api/users/<user_id>` | Remove a patron (blocked if active loans exist) |
| `GET` | `/api/loans` | List circulation loans (`?status=`, `?user_id=`, `?book_id=`) |
| `POST` | `/api/borrow` | Check out a book (`{"user_id": "U101", "book_id": "B001"}`) |
| `POST` | `/api/return` | Return a borrowed book (`{"user_id": "U101", "book_id": "B001"}`) |

---

## Local Setup & Testing (Ubuntu / AWS EC2)

```bash
# 1. Install Python 3.11+ & virtual environment tooling on Ubuntu
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv git curl

# 2. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 3. Run code linting
flake8 app/ database/ tests/ run.py --count --select=E9,F63,F7,F82 --show-source --statistics
flake8 app/ database/ tests/ run.py --count --max-line-length=100 --statistics

# 4. Run full Pytest suite with coverage & JUnit XML
mkdir -p reports
pytest -v --cov=app --cov=database --cov-report=term-missing --junitxml=reports/test-results.xml tests/

# 5. Start server locally (development or Gunicorn production)
python run.py
# Or with Gunicorn on Ubuntu/Linux:
gunicorn --bind 0.0.0.0:5000 --workers 1 --threads 4 run:app
```

Open `http://<EC2_PUBLIC_IP>:5000/` in your browser (ensure EC2 Security Group allows inbound TCP `5000`, or `30080` for Kubernetes NodePort).

---

## Docker Containerization

```bash
# Build production image
docker build -t library-management-platform:v1.0.0 .

# Run container (with optional persistent data volume)
docker run -d -p 5000:5000 --name library-container library-management-platform:v1.0.0

# Verify health
curl http://localhost:5000/api/health
```

---

## Kubernetes / Minikube Orchestration

```bash
minikube start --driver=docker
eval $(minikube docker-env)
docker build -t library-management-platform:v1.0.0 .

kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl get pods -l app=library-platform -o wide
kubectl get svc library-service
minikube service library-service --url
```

Automated CI/CD deployment verification completed using Jenkins and Kubernetes.
