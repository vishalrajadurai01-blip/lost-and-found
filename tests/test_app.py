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
