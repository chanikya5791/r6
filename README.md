# ShopLite Users API (r6)

Source-only fixture service. Run with Python 3.11+ and Flask.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PORT=3001 STATE_DIR="$PWD/.state" .venv/bin/python -m app.main
```

Defaults listen on loopback. Use a fresh STATE_DIR to reset fixture data; do not reuse unrelated service state. Point the cross-repo synthetic clients at these services. See openapi.yaml. Configure matching JWT_SECRET in Users, Catalog and Orders. The default signing key and demo accounts are intentionally public and must not be deployed.

Synthetic accounts: demo@shoplite.local / Demo1234! and admin@shoplite.local / Admin123!. JWT claims include sub, userId, role, iat and exp. Passwords are salted on storage and omitted from responses.

