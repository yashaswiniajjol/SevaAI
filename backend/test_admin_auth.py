import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI, HTTPException, Response
from fastapi.testclient import TestClient
from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.requests import Request

from routers.admin import (
    AdminSignupRequest,
    get_admin_setup,
    get_admin_session,
    login_admin,
    logout_admin,
    router as admin_router,
    signup_admin,
    update_admin_password,
)
from database.database import Base, get_db
from services.admin_auth import (
    ADMIN_COOKIE_NAME,
    admin_signup_enabled,
    authenticate_admin,
    require_admin,
)


class AdminAuthTests(unittest.TestCase):
    def setUp(self):
        self.settings = patch.multiple(
            "services.admin_auth.settings",
            ADMIN_USERNAME="owner",
            ADMIN_PASSWORD="a-long-test-password",
            ADMIN_SESSION_SECRET="test-secret-that-is-long-enough-123456",
            ADMIN_SESSION_TTL_SECONDS=300,
            ADMIN_COOKIE_SECURE=False,
            ADMIN_SIGNUP_ENABLED=False,
        )
        self.settings.start()
        self.addCleanup(self.settings.stop)
        self.environment = patch.dict(os.environ, {}, clear=False)
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def make_request(
        self,
        cookie=None,
        client_host="testclient",
        path="/api/admin/auth/session",
        origin="http://localhost:5173",
    ):
        headers = [(b"origin", origin.encode("ascii"))]
        if cookie:
            headers.append((b"cookie", f"{ADMIN_COOKIE_NAME}={cookie}".encode("ascii")))
        scope = {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": b"",
            "headers": headers,
            "server": ("testserver", 80),
            "client": (client_host, 50000),
            "root_path": "",
        }
        return Request(scope)

    def test_login_sets_http_only_same_site_session_cookie_and_session_accepts_it(self):
        response = Response()
        result = login_admin(
            type("Login", (), {"username": "owner", "password": "a-long-test-password"})(),
            response,
            None,
        )
        cookie = response.headers["set-cookie"]
        session_cookie = cookie.split(";", 1)[0].split("=", 1)[1]

        self.assertEqual(result, {"authenticated": True})
        self.assertIn("httponly", cookie.lower())
        self.assertIn("samesite=strict", cookie.lower())
        self.assertEqual(require_admin(self.make_request(session_cookie)), "owner")
        self.assertEqual(get_admin_session("owner"), {"authenticated": True})

    def test_invalid_or_expired_session_is_rejected(self):
        for value in (None, "invalid", "owner:1:invalid"):
            with self.subTest(cookie=value):
                with self.assertRaises(HTTPException) as raised:
                    require_admin(self.make_request(value))
                self.assertEqual(raised.exception.status_code, 401)

    def test_incorrect_password_is_rejected(self):
        response = Response()
        with self.assertRaises(HTTPException) as raised:
            login_admin(
                type("Login", (), {"username": "owner", "password": "wrong"})(),
                response,
                None,
            )
        self.assertEqual(raised.exception.status_code, 401)
        self.assertNotIn("set-cookie", response.headers)

    def test_password_change_persists_and_requires_current_password(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        session_factory = sessionmaker(bind=engine)
        db = session_factory()
        self.addCleanup(engine.dispose)
        self.addCleanup(db.close)

        with self.assertRaises(HTTPException) as raised:
            update_admin_password(
                type(
                    "PasswordChange",
                    (),
                    {
                        "current_password": "wrong-current-password",
                        "new_password": "new-strong-password",
                    },
                )(),
                "owner",
                db,
            )
        self.assertEqual(raised.exception.status_code, 401)

        result = update_admin_password(
            type(
                "PasswordChange",
                (),
                {
                    "current_password": "a-long-test-password",
                    "new_password": "new-strong-password",
                },
            )(),
            "owner",
            db,
        )
        self.assertEqual(result, {"password_changed": True})
        authenticate_admin("owner", "new-strong-password", db)
        with self.assertRaises(HTTPException) as raised:
            authenticate_admin("owner", "a-long-test-password", db)
        self.assertEqual(raised.exception.status_code, 401)

        restarted_session = session_factory()
        self.addCleanup(restarted_session.close)
        authenticate_admin("owner", "new-strong-password", restarted_session)

    def test_missing_auth_configuration_fails_closed(self):
        with patch.multiple(
            "services.admin_auth.settings",
            ADMIN_USERNAME="",
            ADMIN_PASSWORD="",
            ADMIN_SESSION_SECRET="",
        ):
            with self.assertRaises(HTTPException) as raised:
                require_admin(self.make_request())
        self.assertEqual(raised.exception.status_code, 503)

    def test_admin_signup_is_available_only_for_loopback_requests(self):
        from config import settings

        settings.ADMIN_SIGNUP_ENABLED = True
        self.assertEqual(
            get_admin_setup(self.make_request(client_host="127.0.0.1")),
            {"signup_enabled": True},
        )
        self.assertEqual(
            get_admin_setup(
                self.make_request(
                    client_host="127.0.0.1",
                    origin="https://attacker.example",
                )
            ),
            {"signup_enabled": False},
        )
        req = AdminSignupRequest(
            username="new-owner",
            password="new-long-password",
            confirm_password="new-long-password",
        )
        with self.assertRaises(HTTPException) as raised:
            signup_admin(req, self.make_request(client_host="testclient"))

        self.assertEqual(raised.exception.status_code, 403)
        self.assertTrue(admin_signup_enabled())

    def test_signup_replaces_credentials_once_and_disables_signup(self):
        from config import settings

        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / ".env"
            with open(env_path, "w", encoding="utf-8") as env_file:
                env_file.write("DATABASE_URL=sqlite:///./sevaai.db\n")
            with patch("services.admin_auth.ADMIN_ENV_PATH", env_path):
                settings.ADMIN_SIGNUP_ENABLED = True
                req = AdminSignupRequest(
                    username="new-owner",
                    password="new-long-password",
                    confirm_password="new-long-password",
                )
                result = signup_admin(
                    req,
                    self.make_request(client_host="127.0.0.1", path="/api/admin/auth/signup"),
                )

                self.assertEqual(result, {"registered": True})
                self.assertFalse(admin_signup_enabled())
                authenticate_admin("new-owner", "new-long-password")
                with self.assertRaises(HTTPException):
                    authenticate_admin("owner", "a-long-test-password")
                saved_env = dotenv_values(env_path)
                self.assertEqual(saved_env["ADMIN_USERNAME"], "new-owner")
                self.assertEqual(saved_env["ADMIN_PASSWORD"], "new-long-password")
                self.assertEqual(saved_env["ADMIN_SIGNUP_ENABLED"], "false")
                self.assertGreaterEqual(len(saved_env["ADMIN_SESSION_SECRET"]), 32)

                with self.assertRaises(HTTPException) as raised:
                    signup_admin(
                        req,
                        self.make_request(
                            client_host="127.0.0.1",
                            path="/api/admin/auth/signup",
                        ),
                    )
                self.assertEqual(raised.exception.status_code, 409)

    def test_signup_rejects_mismatched_confirmation(self):
        from config import settings

        settings.ADMIN_SIGNUP_ENABLED = True
        req = AdminSignupRequest(
            username="new-owner",
            password="new-long-password",
            confirm_password="different-password",
        )
        with self.assertRaises(HTTPException) as raised:
            signup_admin(
                req,
                self.make_request(client_host="127.0.0.1", path="/api/admin/auth/signup"),
            )

        self.assertEqual(raised.exception.status_code, 422)
        self.assertTrue(admin_signup_enabled())
        authenticate_admin("owner", "a-long-test-password")

    def test_logout_clears_session_cookie(self):
        response = Response()
        self.assertEqual(logout_admin(response), {"authenticated": False})
        self.assertIn("max-age=0", response.headers["set-cookie"].lower())

    def test_admin_scheme_endpoint_rejects_unauthenticated_requests(self):
        app = FastAPI()
        app.include_router(admin_router)
        app.dependency_overrides = {}

        def no_database():
            yield None

        from database.database import get_db
        app.dependency_overrides[get_db] = no_database

        response = TestClient(app).get("/api/admin/schemes")

        self.assertEqual(response.status_code, 401)

    def test_password_change_endpoint_requires_admin_session(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        session_factory = sessionmaker(bind=engine)

        def db_session():
            db = session_factory()
            try:
                yield db
            finally:
                db.close()

        app = FastAPI()
        app.include_router(admin_router)
        app.dependency_overrides[get_db] = db_session
        client = TestClient(app)
        self.addCleanup(engine.dispose)
        self.addCleanup(client.close)

        unauthenticated = client.post(
            "/api/admin/auth/change-password",
            json={
                "current_password": "a-long-test-password",
                "new_password": "new-strong-password",
            },
        )
        self.assertEqual(unauthenticated.status_code, 401)

        login = client.post(
            "/api/admin/auth/login",
            json={"username": "owner", "password": "a-long-test-password"},
        )
        self.assertEqual(login.status_code, 200)
        change = client.post(
            "/api/admin/auth/change-password",
            json={
                "current_password": "a-long-test-password",
                "new_password": "new-strong-password",
            },
        )
        self.assertEqual(change.status_code, 200)

        client.post("/api/admin/auth/logout")
        new_login = client.post(
            "/api/admin/auth/login",
            json={"username": "owner", "password": "new-strong-password"},
        )
        self.assertEqual(new_login.status_code, 200)


if __name__ == "__main__":
    unittest.main()
