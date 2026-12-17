"""ShopLite Users API (r6). Synthetic accounts only."""
import hashlib, hmac, os, re, secrets, sqlite3, uuid
from flask import Flask, jsonify
from .common import Problem, connect, issue, now, paging, payload, problem_response, text_field, user

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 65536
app.register_error_handler(Problem, problem_response)
FIELDS = "id, email, name, role, createdAt"

def hash_password(password):
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 120000).hex()}"

def verify_password(password, stored):
    salt, _, digest = stored.partition(":")
    return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 120000).hex(), digest)

def seed_users():
    with connect("users") as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users(
                   id TEXT PRIMARY KEY,email TEXT NOT NULL UNIQUE,name TEXT NOT NULL,
                   role TEXT NOT NULL,createdAt TEXT NOT NULL,password TEXT NOT NULL)""")
        for key, email, name, role, password in (
            ("1", "demo@shoplite.local", "Demo Customer", "customer", "Demo1234!"),
            ("2", "admin@shoplite.local", "Demo Admin", "admin", "Admin123!"),
        ):
            if not con.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                con.execute("INSERT OR IGNORE INTO users VALUES(?,?,?,?,?,?)",
                    ("00000000-0000-4000-8000-00000000000" + key, email, name, role, now(), hash_password(password)))
seed_users()

def credentials(data, register=False):
    email = text_field(data, "email", 254).lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise Problem(400, "INVALID_EMAIL", "Provide a valid email")
    password = data.get("password")
    lower = 8 if register else 1
    if not isinstance(password, str) or not lower <= len(password) <= 72:
        raise Problem(400, "INVALID_PASSWORD", f"Password must contain {lower}–72 characters")
    return email, password

@app.get("/health")
def health():
    try:
        with connect("users") as con:
            con.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        return jsonify(status="ok", service="users", checks={"sqlite": "up"})
    except sqlite3.Error:
        return jsonify(status="error", service="users", checks={"sqlite": "down"}), 503

@app.post("/auth/register")
def register():
    data = payload()
    email, password = credentials(data, True)
    account = {"id": str(uuid.uuid4()), "email": email, "name": text_field(data, "name", 100), "role": "customer", "createdAt": now()}
    try:
        with connect("users") as con:
            con.execute("INSERT INTO users VALUES(?,?,?,?,?,?)", (*account.values(), hash_password(password)))
    except sqlite3.IntegrityError:
        raise Problem(409, "EMAIL_EXISTS", "Email already registered") from None
    return jsonify(account), 201

@app.post("/auth/login")
def login():
    email, password = credentials(payload())
    with connect("users") as con:
        row = con.execute("SELECT id,email,name,role,createdAt,password FROM users WHERE email=?", (email,)).fetchone()
    if not row or not verify_password(password, row["password"]):
        raise Problem(401, "INVALID_CREDENTIALS", "Email or password is incorrect")
    account = {field: row[field] for field in FIELDS.split(", ")}
    return jsonify(token=issue(account), tokenType="Bearer", expiresIn="1h", user=account)

def account_response(account_id):
    with connect("users") as con:
        account = con.execute("SELECT " + FIELDS + " FROM users WHERE id=?", (account_id,)).fetchone()
    if not account:
        raise Problem(404, "NOT_FOUND", "User not found")
    return jsonify(dict(account))

@app.get("/users/me")
def get_me():
    return account_response(user()["sub"])

@app.get("/users")
def list_users():
    user(admin=True)
    page, limit = paging()
    with connect("users") as con:
        total = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        rows = con.execute("SELECT " + FIELDS + " FROM users ORDER BY email LIMIT ? OFFSET ?",
                           (limit, (page - 1) * limit)).fetchall()
    return jsonify(items=[dict(r) for r in rows], total=total, page=page, limit=limit)

@app.get("/users/<account_id>")
def details(account_id):
    current = user()
    if current["role"] != "admin" and current["sub"] != account_id:
        raise Problem(403, "FORBIDDEN", "Access denied")
    return account_response(account_id)

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "3001")), debug=False)

