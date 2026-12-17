"""ShopLite customer delivery profiles backed by SQLite."""
import json
import os
import sqlite3
from contextlib import closing

from flask import Flask, request

DB = os.environ.get("PROFILES_DB", "profiles.sqlite3")
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8192


@app.after_request
def add_request_id(response):
    response.headers["X-Request-Id"] = request.headers.get("X-Request-Id", "")
    return response


@app.route("/health", methods=["GET"])
def health():
    return {"status": "ok"}


@app.route("/profiles/<customer>", methods=["GET"])
def get_profile(customer):
    if len(customer) > 64:
        return {"error": "invalid_customer"}, 400
    with closing(sqlite3.connect(DB, timeout=5)) as db:
        row = db.execute("SELECT channels FROM profiles WHERE id=?", (customer,)).fetchone()
    return {"customerId": customer, "channels": json.loads(row[0]) if row else []}


@app.route("/profiles/<customer>", methods=["PUT"])
def put_profile(customer):
    if len(customer) > 64:
        return {"error": "invalid_customer"}, 400
    profile = request.get_json(silent=True)
    channels = profile.get("channels") if isinstance(profile, dict) else None
    if (
        not isinstance(channels, list)
        or len(channels) > 2
        or any(channel not in ("email", "sms") for channel in channels)
        or len(set(channels)) != len(channels)
    ):
        return {"error": "invalid_channels"}, 400
    with closing(sqlite3.connect(DB, timeout=5)) as db, db:
        db.execute(
            "INSERT INTO profiles VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET channels=excluded.channels",
            (customer, json.dumps(channels)),
        )
    return {"customerId": customer, "channels": channels}


@app.route("/profiles/<customer>", methods=["DELETE"])
def delete_profile(customer):
    if len(customer) > 64:
        return {"error": "invalid_customer"}, 400
    with closing(sqlite3.connect(DB, timeout=5)) as db, db:
        db.execute("DELETE FROM profiles WHERE id=?", (customer,))
    return "", 204


if __name__ == "__main__":
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, channels TEXT NOT NULL)")
    app.run(host="127.0.0.1", port=int(os.environ.get("PROFILES_PORT", "18106")))
