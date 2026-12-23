from app import create_app

H = {"X-Requested-With": "fetch"}

def test_posts_and_permissions():
    app = create_app({"SECRET_KEY": "t", "SQLALCHEMY_DATABASE_URI": "sqlite://", "ADMIN_CODE": "code", "SESSION_COOKIE_SECURE": False})
    a, b, admin = app.test_client(), app.test_client(), app.test_client()
    for c, email, extra in ((a, "a@x.edu", {}), (b, "b@x.edu", {}), (admin, "c@x.edu", {"admin_code": "code"})):
        assert c.post("/api/register", json={"email": email, "password": "password123", **extra}, headers=H).status_code == 201
    post = {"kind": "lost", "item": "Blue bottle", "place": "Library", "day": "2026-12-22", "contact": "a@x.edu"}
    assert a.post("/api/posts", json={**post, "day": "x"}, headers=H).status_code == 400
    i = a.post("/api/posts", json=post, headers=H).get_json()["id"]
    assert len(b.get("/api/posts?q=library").get_json()) == 1
    assert b.get("/api/posts?q=%25").get_json() == []
    assert b.delete(f"/api/posts/{i}", headers=H).status_code == 403
    assert a.patch(f"/api/posts/{i}", json={}, headers=H).get_json()["returned"]
    assert admin.delete(f"/api/posts/{i}", headers=H).status_code == 204

def test_claims():
    app = create_app({"SECRET_KEY": "t", "SQLALCHEMY_DATABASE_URI": "sqlite://", "SESSION_COOKIE_SECURE": False})
    a, b = app.test_client(), app.test_client()
    for c, email in ((a, "a@x.edu"), (b, "b@x.edu")):
        c.post("/api/register", json={"email": email, "password": "password123"}, headers=H)
    post = {"kind": "found", "item": "Keys", "place": "Lab", "day": "2026-12-23", "contact": "a@x.edu", "category": "Keys"}
    i = a.post("/api/posts", json=post, headers=H).get_json()["id"]
    r = b.post(f"/api/posts/{i}/claims", json={"message": "Red keyring"}, headers=H)
    assert r.status_code == 201 and r.get_json()["claims"] == []
    cid = a.get("/api/posts").get_json()[0]["claims"][0]["id"]
    assert b.patch(f"/api/claims/{cid}", json={"status": "accepted"}, headers=H).status_code == 403
    assert a.patch(f"/api/claims/{cid}", json={"status": "accepted"}, headers=H).get_json()["returned"]
    assert a.delete(f"/api/posts/{i}", headers=H).status_code == 204

def test_photo_and_stats():
    app = create_app({"SECRET_KEY": "t", "SQLALCHEMY_DATABASE_URI": "sqlite://", "SESSION_COOKIE_SECURE": False})
    c = app.test_client()
    c.post("/api/register", json={"email": "a@x.edu", "password": "password123"}, headers=H)
    post = {"kind": "lost", "item": "Bag", "place": "Library", "day": "2026-12-23", "contact": "a@x.edu", "category": "Bags"}
    assert c.post("/api/posts", json={**post, "photo": "javascript:x"}, headers=H).status_code == 400
    good = "data:image/jpeg;base64,AAAA"
    assert c.post("/api/posts", json={**post, "photo": good}, headers=H).get_json()["photo"] == good
    assert c.get("/api/stats").get_json() == {"total": 1, "open": 1, "returned": 0}
