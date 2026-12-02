from fastapi.testclient import TestClient

from app import app
from generator import detect, generate_rules, generate, to_csv


def test_detects_fields_and_actions():
    fields, actions = detect("User logs in with email and password")
    assert "email" in fields and "password" in fields
    assert actions == []  # "logs in" is not "log in"
    fields, actions = detect("As a user I want to log in with my username and password")
    assert "username" in fields and "name" not in fields
    assert "Login" in actions


def test_login_cases_cover_main_types():
    cases = generate_rules("As a user I want to log in with email and password.")
    types = {c.type for c in cases}
    assert {"Positive", "Negative", "Boundary", "Security", "Usability"} <= types
    titles = [c.title for c in cases]
    assert "Login with wrong password" in titles
    assert len({c.id for c in cases}) == len(cases)  # unique IDs


def test_empty_requirement_raises():
    try:
        generate("   ")
        assert False
    except ValueError:
        pass


def test_csv_has_header_and_rows():
    cases = generate_rules("Upload a profile picture")
    csv_text = to_csv(cases)
    assert csv_text.splitlines()[0].startswith("id,title,type")
    assert "Upload a file larger than the size limit" in csv_text


def test_api():
    client = TestClient(app)
    r = client.post("/api/generate", json={"requirement": "Sign up with email and phone", "mode": "rules"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "rules" and body["count"] > 5
    assert isinstance(body["test_cases"][0]["steps"], list)
    assert client.get("/").status_code == 200
