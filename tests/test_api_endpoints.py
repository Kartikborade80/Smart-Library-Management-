"""HTTP integration tests for REST API endpoints and Web UI routes."""

import pytest

from app import create_app
from database.db import db


@pytest.fixture
def client():
    """Provide an isolated Flask test client with reset database state."""
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        db.reset()
        yield test_client
        db.reset()


def test_healthcheck_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    json_data = response.get_json()
    assert json_data["status"] == "UP"
    assert "Enterprise Smart Library" in json_data["service"]


def test_api_list_books(client):
    response = client.get("/api/books")
    assert response.status_code == 200
    json_data = response.get_json()
    assert json_data["count"] == 17


def test_api_borrow_endpoint(client):
    payload = {"user_id": "M001", "book_id": "B001"}
    response = client.post("/api/borrow", json=payload)
    assert response.status_code == 200
    assert response.get_json()["message"] == "Book checked out successfully"


def test_web_dashboard_route_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Enterprise Smart Library Management Platform" in html
    assert "Aarav Kulkarni" in html
    assert "Clean Code" in html
    assert "R001" in html


def test_api_users_crud_and_aliases(client):
    create_res = client.post(
        "/api/users",
        json={
            "member_id": "M020",
            "full_name": "Barbara Liskov",
            "email": "liskov@example.com",
            "membership_type": "Faculty",
            "status": "Active",
            "join_date": "2026-01-10",
        },
    )
    assert create_res.status_code == 201
    assert create_res.get_json()["user"]["max_quota"] == 5

    get_res = client.get("/api/users/M020")
    assert get_res.status_code == 200
    assert get_res.get_json()["join_date"] == "2026-01-10"

    list_res = client.get("/api/users?role=Faculty")
    assert list_res.status_code == 200
    assert any(u["user_id"] == "M020" for u in list_res.get_json()["users"])

    del_res = client.delete("/api/users/M020")
    assert del_res.status_code == 200

    missing_res = client.get("/api/users/M020")
    assert missing_res.status_code == 404


def test_api_books_crud_and_return_flow(client):
    add_res = client.post(
        "/api/books",
        json={
            "book_id": "B500",
            "title": "Release It!",
            "author": "Michael T. Nygard",
            "isbn": "978-1680502398",
            "total_copies": 2,
            "category": "Operations",
        },
    )
    assert add_res.status_code == 201

    upd_res = client.put("/api/books/B500", json={"total_copies": 4})
    assert upd_res.status_code == 200
    assert upd_res.get_json()["book"]["available_copies"] == 4

    borrow_res = client.post("/api/borrow", json={"member_id": "M001", "book_id": "B500"})
    assert borrow_res.status_code == 200

    loans_res = client.get("/api/loans?status=ACTIVE")
    assert loans_res.status_code == 200
    assert loans_res.get_json()["count"] == 1

    ret_res = client.post("/api/return", json={"member_id": "M001", "book_id": "B500"})
    assert ret_res.status_code == 200
    assert ret_res.get_json()["loan"]["status"] == "RETURNED"

    stats_res = client.get("/api/stats")
    assert stats_res.status_code == 200
    assert stats_res.get_json()["returned_loans"] == 1

    del_res = client.delete("/api/books/B500")
    assert del_res.status_code == 200


def test_api_invalid_payloads_return_json_400(client):
    bad_json = client.post(
        "/api/books",
        data="{not-json",
        content_type="application/json",
    )
    assert bad_json.status_code == 400
    assert "error" in bad_json.get_json()

    bad_copies = client.post(
        "/api/books",
        json={
            "book_id": "B501",
            "title": "Bad",
            "author": "Auth",
            "isbn": "123",
            "total_copies": None,
        },
    )
    assert bad_copies.status_code == 400

    # Suspended member should be rejected with 400
    client.put("/api/users/M004", json={"status": "Suspended"})
    susp_borrow = client.post("/api/borrow", json={"member_id": "M004", "book_id": "B001"})
    assert susp_borrow.status_code == 400

    missing_route = client.get("/api/nonexistent")
    assert missing_route.status_code == 404
    assert "error" in missing_route.get_json()

    wrong_method = client.delete("/api/health")
    assert wrong_method.status_code == 405
    assert "error" in wrong_method.get_json()

    list_body = client.post("/api/users", json=["not", "a", "dict"])
    assert list_body.status_code == 400

    bool_copies = client.post(
        "/api/books",
        json={
            "book_id": "B502",
            "title": "Bool",
            "author": "Auth",
            "isbn": "123",
            "total_copies": True,
        },
    )
    assert bool_copies.status_code == 400

    str_copies = client.post(
        "/api/books",
        json={
            "book_id": "B503",
            "title": "String Int",
            "author": "Auth",
            "isbn": "978-0000000003",
            "total_copies": "3",
        },
    )
    assert str_copies.status_code == 201
    assert client.get("/api/books/B503").get_json()["total_copies"] == 3
    assert client.get("/api/books/NO_SUCH").status_code == 404
    assert client.put("/api/books/NO_SUCH", json={"title": "X"}).status_code == 404
    assert client.delete("/api/books/NO_SUCH").status_code == 404
    assert client.delete("/api/users/NO_SUCH").status_code == 404


def test_optional_json_persistence(tmp_path, monkeypatch):
    data_file = tmp_path / "library.json"
    monkeypatch.setenv("LIBRARY_DATA_FILE", str(data_file))
    db.reset()
    assert data_file.exists()
    db.books["B999"] = {
        "book_id": "B999",
        "title": "Persisted",
        "author": "Author",
        "isbn": "999",
        "total_copies": 1,
        "available_copies": 1,
        "category": "General",
        "shelf_location": "A-1",
    }
    db.persist()
    db.books.clear()
    db._init_db()
    assert "B999" in db.books
    monkeypatch.delenv("LIBRARY_DATA_FILE", raising=False)
    db.reset()


def test_favicon_renewals_user_update_and_reservations(client):
    fav = client.get("/favicon.ico")
    assert fav.status_code == 200
    assert "image/svg+xml" in fav.content_type

    upd = client.put(
        "/api/users/M001",
        json={"name": "Aarav K.", "department": "AI Systems"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["user"]["department"] == "AI Systems"

    loan_res = client.post("/api/borrow", json={"user_id": "M001", "book_id": "B001"})
    loan_id = loan_res.get_json()["loan"]["loan_id"]

    renew_res = client.post(f"/api/loans/{loan_id}/renew")
    assert renew_res.status_code == 200
    assert renew_res.get_json()["loan"]["renewals"] == 1

    hold_res = client.post(
        "/api/reservations",
        json={"member_id": "M002", "book_id": "B005"},
    )
    assert hold_res.status_code == 201
    res_id = hold_res.get_json()["reservation"]["reservation_id"]
    assert res_id == "R002"
    assert hold_res.get_json()["reservation"]["status"] == "Pending"

    list_res = client.get("/api/reservations")
    assert list_res.status_code == 200
    assert list_res.get_json()["count"] == 2

    del_res = client.delete(f"/api/reservations/{res_id}")
    assert del_res.status_code == 200


def test_api_auto_id_config_and_live_book_availability_delete(client):
    cfg_get = client.get("/api/config/ids")
    assert cfg_get.status_code == 200
    assert cfg_get.get_json()["previews"]["Student"] == "STU-001"
    assert cfg_get.get_json()["previews"]["Faculty"] == "FAC-001"

    stu_res = client.post(
        "/api/users",
        json={
            "auto_id": True,
            "name": "Neha Rao",
            "email": "neha.rao@example.edu",
            "role": "Student",
            "department": "Computer Science",
        },
    )
    assert stu_res.status_code == 201
    assert stu_res.get_json()["user"]["user_id"] == "STU-001"

    fac_res = client.post(
        "/api/users",
        json={
            "name": "Dr. Amitabh Sen",
            "email": "amitabh.sen@example.edu",
            "role": "Faculty",
        },
    )
    assert fac_res.status_code == 201
    assert fac_res.get_json()["user"]["user_id"] == "FAC-001"

    cfg_put = client.put(
        "/api/config/ids",
        json={"student_prefix": "ST", "faculty_prefix": "FC", "separator": "_", "padding": 4},
    )
    assert cfg_put.status_code == 200
    assert client.get("/api/users/next-id?role=Student").get_json()["next_id"] == "ST_0001"
    assert client.get("/api/users/next-id?role=Faculty").get_json()["next_id"] == "FC_0001"

    # Live availability change on B005 (0/3 -> 2/3) promotes R001 to Ready
    avail_put = client.put("/api/books/B005", json={"available_copies": 2})
    assert avail_put.status_code == 200
    assert avail_put.get_json()["book"]["available_copies"] == 2
    assert any(
        r["reservation_id"] == "R001" and r["status"] == "Ready"
        for r in client.get("/api/reservations").get_json()["reservations"]
    )

    # Live delete with force=true on seeded B001 (0 active tracked loans)
    del_b001 = client.delete("/api/books/B001?force=true")
    assert del_b001.status_code == 200
    assert client.get("/api/books/B001").status_code == 404

    # Active tracked loan blocks delete even with force=true
    client.post("/api/borrow", json={"member_id": "M001", "book_id": "B002"})
    blocked = client.delete("/api/books/B002?force=true")
    assert blocked.status_code == 400
