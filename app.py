import hmac, os, re, secrets
from datetime import date
from functools import wraps
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, abort, g, jsonify, request, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
db = SQLAlchemy()
class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="student")

class Post(db.Model):
    __tablename__ = "posts"
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    kind = db.Column(db.String(5), nullable=False)
    item = db.Column(db.String(100), nullable=False)
    place = db.Column(db.String(100), nullable=False)
    day = db.Column(db.Date, nullable=False)
    contact = db.Column(db.String(100), nullable=False)
    returned = db.Column(db.Boolean, nullable=False, default=False)
    category = db.Column(db.String(20), nullable=False, default="Other", server_default="Other")
    description = db.Column(db.String(500), nullable=False, default="", server_default="")
    photo = db.Column(db.Text, nullable=False, default="", server_default="")

class Claim(db.Model):
    __tablename__ = "claims"
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.String(300), nullable=False)
    status = db.Column(db.String(10), nullable=False, default="pending")

CATEGORIES = ('Electronics', 'Bags', 'Accessories', 'Stationery', 'ID and cards', 'Keys', 'Other')

class Invalid(Exception):
    pass

def field(data, name, max_len, min_len=1):
    v = data.get(name, "")
    if not isinstance(v, str) or not min_len <= len(v.strip()) <= max_len:
        raise Invalid(f"{name} must be {min_len} to {max_len} characters")
    return v.strip()

def create_app(config=None):
    app = Flask(__name__)
    url = os.getenv("DATABASE_URL", "sqlite:///lostfound.db")
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY"), SQLALCHEMY_DATABASE_URI=url,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        ADMIN_CODE=os.getenv("ADMIN_CODE", ""), MAX_CONTENT_LENGTH=200_000,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1")
    app.config.update(config or {})
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Set SECRET_KEY (see .env.example)")
    db.init_app(app)
    with app.app_context():
        db.create_all()
        # Add the new columns to an existing database without losing its posts.
        have = {c["name"] for c in inspect(db.engine).get_columns("posts")}
        with db.engine.begin() as con:
            for name, size, default in (("category", 20, "Other"), ("description", 500, "")):
                if name not in have:
                    con.execute(text(f"ALTER TABLE posts ADD COLUMN {name} VARCHAR({size}) NOT NULL DEFAULT '{default}'"))
            if "photo" not in have:
                con.execute(text("ALTER TABLE posts ADD COLUMN photo TEXT NOT NULL DEFAULT ''"))

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise Invalid("Send a JSON object")
        return data

    def login_required(fn):
        @wraps(fn)
        def inner(*a, **kw):
            g.user = db.session.get(User, session.get("uid", 0))
            if not g.user:
                return jsonify(error="Sign in first"), 401
            return fn(*a, **kw)
        return inner

    @app.before_request
    def csrf_guard():
        # Cross-site pages cannot set this header without a CORS preflight, which we never allow.
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.headers.get("X-Requested-With") != "fetch":
            return jsonify(error="Missing X-Requested-With header"), 403

    @app.errorhandler(Invalid)
    def invalid(e):
        return jsonify(error=str(e)), 400

    @app.errorhandler(HTTPException)
    def http_error(e):
        return jsonify(error=e.name), e.code

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.get("/healthz")
    def health():
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok")

    @app.get("/api/stats")
    def stats():
        total = Post.query.count()
        returned = Post.query.filter_by(returned=True).count()
        return jsonify(total=total, open=total - returned, returned=returned)

    @app.post("/api/register")
    def register():
        d = body()
        email = field(d, "email", 254, 3).lower()
        password = d.get("password")
        if "@" not in email:
            raise Invalid("Enter a valid email")
        if not isinstance(password, str) or not 10 <= len(password) <= 128:
            raise Invalid("password must be 10 to 128 characters")
        code = str(d.get("admin_code") or "")
        role = "student"
        if code:
            expected = app.config["ADMIN_CODE"]
            if not expected or not hmac.compare_digest(code.encode(), expected.encode()):
                raise Invalid("Admin code is incorrect")
            role = "admin"
        if User.query.filter_by(email=email).first():
            return jsonify(error="That email is already registered"), 409
        user = User(email=email, password_hash=generate_password_hash(password), role=role)
        db.session.add(user)
        db.session.commit()
        session.clear()
        session["uid"] = user.id
        return jsonify(email=email, role=role), 201

    @app.post("/api/login")
    def login():
        d = body()
        user = User.query.filter_by(email=str(d.get("email", "")).strip().lower()).first()
        if not user or not check_password_hash(user.password_hash, str(d.get("password", ""))):
            return jsonify(error="Email or password is incorrect"), 401
        session.clear()
        session["uid"] = user.id
        return jsonify(email=user.email, role=user.role)

    @app.post("/api/logout")
    def logout():
        session.clear()
        return "", 204

    @app.get("/api/me")
    @login_required
    def me():
        return jsonify(email=g.user.email, role=g.user.role)

    def mine(post_id):
        post = db.get_or_404(Post, post_id)
        if g.user.role != "admin" and post.owner_id != g.user.id:
            abort(403)
        return post

    def show(p):
        owner = g.user.role == "admin" or p.owner_id == g.user.id
        claims = Claim.query.filter_by(post_id=p.id).order_by(Claim.id).all()
        mine_claim = next((c for c in claims if c.user_id == g.user.id), None)
        return {"photo": p.photo, "category": p.category, "description": p.description,
                "my_claim": mine_claim.status if mine_claim else None, "is_mine": p.owner_id == g.user.id,
                "claims": [{"id": c.id, "message": c.message, "status": c.status,
                            "email": db.session.get(User, c.user_id).email} for c in claims] if owner else [],
                "id": p.id, "kind": p.kind, "item": p.item, "place": p.place, "day": p.day.isoformat(),
                "contact": p.contact, "returned": p.returned,
                "can_edit": g.user.role == "admin" or p.owner_id == g.user.id}

    @app.get("/api/posts")
    @login_required
    def list_posts():
        q = Post.query
        term = request.args.get("q", "").strip()[:100]
        if term:
            q = q.filter(db.or_(Post.item.icontains(term, autoescape=True), Post.place.icontains(term, autoescape=True)))
        return jsonify([show(p) for p in q.order_by(Post.id.desc()).limit(200)])

    @app.post("/api/posts")
    @login_required
    def create_post():
        d = body()
        if d.get("kind") not in ("lost", "found"):
            raise Invalid("kind must be lost or found")
        try:
            day = date.fromisoformat(str(d.get("day")))
        except ValueError:
            raise Invalid("Choose a valid date")
        category = d.get("category", "Other")
        if category not in CATEGORIES:
            raise Invalid("Choose a category from the list")
        photo = d.get("photo", "")
        if photo and not (isinstance(photo, str) and len(photo) <= 150_000 and re.fullmatch(r"data:image/jpeg;base64,[A-Za-z0-9+/=]+", photo)):
            raise Invalid("Choose a smaller photo")
        post = Post(photo=photo, category=category, description=field(d, "description", 500, 0), owner_id=g.user.id, kind=d["kind"], day=day, item=field(d, "item", 100),
                    place=field(d, "place", 100), contact=field(d, "contact", 100))
        db.session.add(post)
        db.session.commit()
        return jsonify(show(post)), 201

    @app.patch("/api/posts/<int:post_id>")
    @login_required
    def mark_returned(post_id):
        post = mine(post_id)
        post.returned = True
        db.session.commit()
        return jsonify(show(post))

    @app.delete("/api/posts/<int:post_id>")
    @login_required
    def delete_post(post_id):
        post = mine(post_id)
        Claim.query.filter_by(post_id=post.id).delete()
        db.session.delete(post)
        db.session.commit()
        return "", 204

    @app.post("/api/posts/<int:post_id>/claims")
    @login_required
    def claim(post_id):
        post = db.get_or_404(Post, post_id)
        if post.owner_id == g.user.id or post.returned:
            raise Invalid("You cannot respond to this post")
        if Claim.query.filter_by(post_id=post.id, user_id=g.user.id).first():
            return jsonify(error="You already sent a request"), 409
        db.session.add(Claim(post_id=post.id, user_id=g.user.id, message=field(body(), "message", 300, 5)))
        db.session.commit()
        return jsonify(show(post)), 201

    @app.patch("/api/claims/<int:claim_id>")
    @login_required
    def decide(claim_id):
        c = db.get_or_404(Claim, claim_id)
        post = mine(c.post_id)
        status = body().get("status")
        if status not in ("accepted", "rejected"):
            raise Invalid("status must be accepted or rejected")
        if c.status != "pending" or post.returned:
            raise Invalid("This request is already closed")
        c.status = status
        if status == "accepted":
            post.returned = True
            Claim.query.filter(Claim.post_id == post.id, Claim.id != c.id).update({"status": "rejected"})
        db.session.commit()
        return jsonify(show(post))

    return app
