"""Password hashing (PBKDF2-SHA256), signed session tokens, guest sessions, and optional Google auth."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

from app.db.app_db import AppDatabase, utcnow_iso
from app.models.auth import AccountDataSummary, DeleteDataResponse, UserProfile

_PBKDF2_ITERATIONS = 200_000


class AuthError(Exception):
    """Authentication/authorization error."""


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iters_s, salt, digest_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iters_s))
        return hmac.compare_digest(dk.hex(), digest_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    padding = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + padding)


def sign_session_token(payload: dict[str, Any], secret_key: str, ttl_seconds: int = 86400 * 7) -> str:
    body = dict(payload)
    body["exp"] = int(time.time()) + ttl_seconds
    encoded = _b64url_encode(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(secret_key.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded}.{_b64url_encode(sig)}"


def verify_session_token(token: str, secret_key: str) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    parts = token.split(".", 1)
    if len(parts) != 2:
        return None
    encoded, sig_b64 = parts
    expected = hmac.new(secret_key.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(_b64url_encode(expected), sig_b64):
        return None
    try:
        payload = json.loads(_b64url_decode(encoded).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


class AuthService:
    def __init__(self, db: AppDatabase, secret_key: str, google_client_id: str = "") -> None:
        self.db = db
        self.secret_key = secret_key
        self.google_client_id = google_client_id.strip()

    def register_local(self, email: str, password: str, name: str = "") -> tuple[UserProfile, str]:
        norm_email = email.strip().lower()
        if "@" not in norm_email or "." not in norm_email.split("@")[-1]:
            raise AuthError("Please enter a valid email address.")
        if len(password) < 8:
            raise AuthError("Password must be at least 8 characters long.")
        existing = self.db.fetch_one("SELECT id FROM users WHERE email = ?", (norm_email,))
        if existing:
            raise AuthError("An account with this email already exists.")
        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        pw_hash = hash_password(password)
        display_name = name.strip() or norm_email.split("@")[0]
        self.db.execute(
            """
            INSERT INTO users (id, email, name, password_hash, auth_provider, created_at)
            VALUES (?, ?, ?, ?, 'local', ?)
            """,
            (user_id, norm_email, display_name, pw_hash, utcnow_iso()),
        )
        profile = UserProfile(id=user_id, email=norm_email, name=display_name, auth_provider="local")
        token = sign_session_token(
            {"sid": f"u:{user_id}", "uid": user_id, "guest": False},
            self.secret_key,
        )
        return profile, token

    def login_local(self, email: str, password: str) -> tuple[UserProfile, str]:
        norm_email = email.strip().lower()
        row = self.db.fetch_one("SELECT * FROM users WHERE email = ?", (norm_email,))
        if not row or not row["password_hash"] or not verify_password(password, row["password_hash"]):
            raise AuthError("Invalid email or password.")
        profile = UserProfile(
            id=row["id"],
            email=row["email"],
            name=row["name"],
            auth_provider=row["auth_provider"],
        )
        token = sign_session_token(
            {"sid": f"u:{row['id']}", "uid": row["id"], "guest": False},
            self.secret_key,
        )
        return profile, token

    def login_google(self, id_token: str) -> tuple[UserProfile, str]:
        if not self.google_client_id:
            raise AuthError("Google sign-in is not configured on this server (missing GOOGLE_CLIENT_ID).")
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    "https://oauth2.googleapis.com/tokeninfo",
                    params={"id_token": id_token},
                )
        except httpx.HTTPError as exc:
            raise AuthError("Could not verify Google credential.") from exc
        if resp.status_code != 200:
            raise AuthError("Invalid Google credential.")
        data = resp.json()
        if data.get("aud") != self.google_client_id:
            raise AuthError("Google token audience mismatch.")
        email = str(data.get("email", "")).strip().lower()
        if not email or data.get("email_verified") not in {"true", True}:
            raise AuthError("Google account email is not verified.")
        name = str(data.get("name") or email.split("@")[0])

        existing = self.db.fetch_one("SELECT * FROM users WHERE email = ?", (email,))
        if existing:
            user_id = existing["id"]
        else:
            user_id = f"usr_{uuid.uuid4().hex[:12]}"
            self.db.execute(
                """
                INSERT INTO users (id, email, name, password_hash, auth_provider, created_at)
                VALUES (?, ?, ?, NULL, 'google', ?)
                """,
                (user_id, email, name, utcnow_iso()),
            )
        profile = UserProfile(id=user_id, email=email, name=name, auth_provider="google")
        token = sign_session_token(
            {"sid": f"u:{user_id}", "uid": user_id, "guest": False},
            self.secret_key,
        )
        return profile, token

    def get_user(self, user_id: str) -> UserProfile | None:
        row = self.db.fetch_one("SELECT id, email, name, auth_provider FROM users WHERE id = ?", (user_id,))
        if not row:
            return None
        return UserProfile(
            id=row["id"],
            email=row["email"],
            name=row["name"],
            auth_provider=row["auth_provider"],
        )

    def new_guest_token(self) -> tuple[str, str]:
        sid = f"g:{uuid.uuid4().hex[:16]}"
        token = sign_session_token({"sid": sid, "uid": None, "guest": True}, self.secret_key)
        return sid, token

    def get_data_summary(self, session_id: str, user_id: str | None) -> AccountDataSummary:
        if user_id:
            ds_row = self.db.fetch_one(
                "SELECT COUNT(*) AS cnt FROM datasets WHERE user_id = ? OR owner_session_id = ?",
                (user_id, session_id),
            )
            gl_row = self.db.fetch_one(
                """
                SELECT COUNT(*) AS cnt FROM glossary_entries g
                JOIN datasets d ON d.id = g.dataset_id
                WHERE d.user_id = ? OR d.owner_session_id = ?
                """,
                (user_id, session_id),
            )
            hi_row = self.db.fetch_one(
                """
                SELECT COUNT(*) AS cnt FROM query_history h
                JOIN datasets d ON d.id = h.dataset_id
                WHERE d.user_id = ? OR d.owner_session_id = ?
                """,
                (user_id, session_id),
            )
            st_row = self.db.fetch_one(
                "SELECT COUNT(*) AS cnt FROM study_documents WHERE user_id = ? OR owner_session_id = ?",
                (user_id, session_id),
            )
        else:
            ds_row = self.db.fetch_one(
                "SELECT COUNT(*) AS cnt FROM datasets WHERE owner_session_id = ?",
                (session_id,),
            )
            gl_row = self.db.fetch_one(
                """
                SELECT COUNT(*) AS cnt FROM glossary_entries g
                JOIN datasets d ON d.id = g.dataset_id
                WHERE d.owner_session_id = ?
                """,
                (session_id,),
            )
            hi_row = self.db.fetch_one(
                """
                SELECT COUNT(*) AS cnt FROM query_history h
                JOIN datasets d ON d.id = h.dataset_id
                WHERE d.owner_session_id = ?
                """,
                (session_id,),
            )
            st_row = self.db.fetch_one(
                "SELECT COUNT(*) AS cnt FROM study_documents WHERE owner_session_id = ?",
                (session_id,),
            )
        return AccountDataSummary(
            dataset_count=int(ds_row["cnt"] if ds_row else 0),
            glossary_count=int(gl_row["cnt"] if gl_row else 0),
            history_count=int(hi_row["cnt"] if hi_row else 0),
            study_document_count=int(st_row["cnt"] if st_row else 0),
        )

    def delete_user_data(
        self,
        session_id: str,
        user_id: str | None,
        *,
        delete_account: bool = False,
    ) -> DeleteDataResponse:
        if user_id:
            datasets = self.db.fetch_all(
                "SELECT id, db_path FROM datasets WHERE user_id = ? OR owner_session_id = ?",
                (user_id, session_id),
            )
            study_docs = self.db.fetch_all(
                "SELECT id FROM study_documents WHERE user_id = ? OR owner_session_id = ?",
                (user_id, session_id),
            )
        else:
            datasets = self.db.fetch_all(
                "SELECT id, db_path FROM datasets WHERE owner_session_id = ?",
                (session_id,),
            )
            study_docs = self.db.fetch_all(
                "SELECT id FROM study_documents WHERE owner_session_id = ?",
                (session_id,),
            )

        for ds in datasets:
            db_path = Path(str(ds["db_path"]))
            if db_path.exists():
                db_path.unlink(missing_ok=True)
            self.db.execute("DELETE FROM datasets WHERE id = ?", (ds["id"],))

        for doc in study_docs:
            self.db.execute("DELETE FROM study_documents WHERE id = ?", (doc["id"],))

        self.db.execute("DELETE FROM session_quota WHERE session_id = ?", (session_id,))

        account_deleted = False
        if delete_account and user_id:
            self.db.execute("DELETE FROM email_tokens WHERE user_id = ?", (user_id,))
            self.db.execute("DELETE FROM users WHERE id = ?", (user_id,))
            account_deleted = True

        msg = (
            "Your account and all associated data have been permanently deleted."
            if account_deleted
            else "All your uploaded datasets, glossaries, history, and study documents have been deleted."
        )
        return DeleteDataResponse(
            deleted_datasets=len(datasets),
            deleted_study_documents=len(study_docs),
            account_deleted=account_deleted,
            message=msg,
        )
