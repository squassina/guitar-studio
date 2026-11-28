import hashlib
import hmac
import secrets
import sqlite3

MIN_PASSWORD = 8
_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    _, n, r, p, salt, digest = stored.split("$")
    candidate = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p)
    )
    return hmac.compare_digest(candidate.hex(), digest)


def get(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM setting WHERE key = ?", (key,)).fetchone()
    return None if row is None else str(row[0])


def setup(conn: sqlite3.Connection, password: str) -> str:
    """Store the first password and a fresh session secret. Raises IntegrityError if already set."""
    secret = secrets.token_hex(32)
    with conn:
        # Plain INSERT: a concurrent second setup hits the primary key and fails.
        conn.execute(
            "INSERT INTO setting (key, value) VALUES ('password_hash', ?)",
            (hash_password(password),),
        )
        conn.execute(
            "INSERT INTO setting (key, value) VALUES ('session_secret', ?)"
            " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            (secret,),
        )
    return session_token(secret)


def session_token(secret: str) -> str:
    # One session value per install; reset rotates the secret and logs everyone out.
    return hmac.new(secret.encode(), b"session", hashlib.sha256).hexdigest()


def reset(conn: sqlite3.Connection) -> None:
    with conn:
        conn.execute("DELETE FROM setting WHERE key IN ('password_hash', 'session_secret')")
