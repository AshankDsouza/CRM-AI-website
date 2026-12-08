USER = {"email": "Jane@Example.com", "full_name": "Jane Doe", "password": "supersecret"}


def test_signup_login_me(client):
    r = client.post("/api/auth/signup", json=USER)
    assert r.status_code == 201
    assert r.json()["user"]["email"] == "jane@example.com"

    r = client.post("/api/auth/login", json={"email": "jane@example.com", "password": "supersecret"})
    assert r.status_code == 200
    token = r.json()["access_token"]

    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Jane Doe"


def test_duplicate_signup(client):
    client.post("/api/auth/signup", json=USER)
    assert client.post("/api/auth/signup", json=USER).status_code == 409


def test_bad_password(client):
    client.post("/api/auth/signup", json=USER)
    r = client.post("/api/auth/login", json={"email": USER["email"], "password": "wrongpass"})
    assert r.status_code == 401


def test_short_password_rejected(client):
    assert client.post("/api/auth/signup", json={**USER, "password": "short"}).status_code == 422


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_seed_loads_sample_data_once(tmp_path, monkeypatch, capsys):
    from contextlib import closing

    from app import seed as seed_module
    from app.database import connect

    def count(db, table: str) -> int:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    seed_module.seed()
    with closing(connect()) as db:
        counts = [count(db, t) for t in ("users", "accounts", "claims", "payments", "activities")]
        assert counts == [1, 8, 63, 13, 135]
        db.execute("UPDATE claims SET status = 'Paid' WHERE id = 1")  # a change made in the app
        db.commit()

    seed_module.seed()  # e.g. a container restart
    assert capsys.readouterr().out.count("already has data") == 4
    with closing(connect()) as db:
        assert db.execute("SELECT status FROM claims WHERE id = 1").fetchone()[0] == "Paid"
        assert count(db, "activities") == 135

    monkeypatch.setenv("SEED_DATA_DIR", str(tmp_path / "missing"))
    seed_module.seed()
    assert "no data folder" in capsys.readouterr().out
