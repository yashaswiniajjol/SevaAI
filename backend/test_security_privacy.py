import asyncio
import hashlib
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import Request, Response
from sqlalchemy.exc import OperationalError

from main import handle_database_error
from pipeline.conversation_manager import ConversationManager
from pipeline.pii_scrubber import PIIScrubber
from pipeline.translator import MultilingualTranslator
from services.session_identity import SESSION_OWNER_COOKIE, session_client_id
from services.text_to_speech import TextToSpeechService


class _FakeQuery:
    def __init__(self, result=None):
        self.result = result
        self.filters = []

    def filter(self, *args, **kwargs):
        self.filters.append((args, kwargs))
        return self

    def first(self):
        return self.result

    def delete(self):
        return 0


class _FakeDatabase:
    def __init__(self, result=None, commit_error=None):
        self.query_result = _FakeQuery(result)
        self.queries = []
        self.commit_error = commit_error

    def query(self, *args, **kwargs):
        self.queries.append((args, kwargs))
        return self.query_result

    def add(self, _item):
        pass

    def close(self):
        pass

    def commit(self):
        if self.commit_error:
            raise RuntimeError(self.commit_error)

    def rollback(self):
        pass


class PrivacySecurityTests(unittest.TestCase):
    @staticmethod
    def _request(scheme, cookie=""):
        headers = [(b"host", b"api.example.test")]
        if cookie:
            headers.append((b"cookie", f"{SESSION_OWNER_COOKIE}={cookie}".encode("ascii")))
        port = 443 if scheme == "https" else 80
        return Request({
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": scheme,
            "path": "/api/chat",
            "raw_path": b"/api/chat",
            "query_string": b"",
            "headers": headers,
            "server": ("api.example.test", port),
            "client": ("testclient", 123),
        })

    def test_owner_cookie_is_http_only_secure_and_hashed(self):
        response = Response()

        client_id = session_client_id(self._request("https"), response)
        set_cookie = response.headers["set-cookie"].lower()

        self.assertIn("httponly", set_cookie)
        self.assertIn("secure", set_cookie)
        self.assertIn("samesite=none", set_cookie)
        self.assertIn("path=/api/chat", set_cookie)
        token = response.headers["set-cookie"].split(";", 1)[0].split("=", 1)[1]
        self.assertEqual(client_id, hashlib.sha256(token.encode("ascii")).hexdigest())

    def test_local_owner_cookie_supports_http_development(self):
        response = Response()

        session_client_id(self._request("http"), response)
        set_cookie = response.headers["set-cookie"].lower()

        self.assertIn("httponly", set_cookie)
        self.assertNotIn("secure", set_cookie)
        self.assertIn("samesite=lax", set_cookie)

    def test_owner_cookie_can_be_forced_secure_behind_tls_proxy(self):
        response = Response()

        with patch("services.session_identity.settings.SESSION_OWNER_COOKIE_SECURE", True):
            session_client_id(self._request("http"), response)

        set_cookie = response.headers["set-cookie"].lower()
        self.assertIn("secure", set_cookie)
        self.assertIn("samesite=none", set_cookie)

    def test_valid_owner_cookie_is_reused_without_reissuing(self):
        token = "A" * 43
        response = Response()

        client_id = session_client_id(self._request("https", token), response)

        self.assertEqual(client_id, hashlib.sha256(token.encode("ascii")).hexdigest())
        self.assertNotIn("set-cookie", response.headers)

    def test_scrubs_bank_account_and_counts_it(self):
        scrubbed, detected = PIIScrubber().scrub("Account: 1234567890123456")

        self.assertIn("[BANK_ACCOUNT_REDACTED]", scrubbed)
        self.assertNotIn("1234567890123456", scrubbed)
        self.assertEqual(detected["bank_accounts"], 1)

    def test_scrubs_spaced_and_hyphenated_bank_account_numbers(self):
        for separator in (" ", "  ", "-"):
            with self.subTest(separator=separator):
                account = separator.join(("1234", "5678", "9012", "3456"))
                scrubbed, detected = PIIScrubber().scrub(f"Account: {account}")

                self.assertIn("[BANK_ACCOUNT_REDACTED]", scrubbed)
                self.assertNotIn(account, scrubbed)
                self.assertEqual(detected["bank_accounts"], 1)
                self.assertEqual(detected["aadhaar_numbers"], 0)

    def test_profile_sanitization_removes_aliases_and_scrubs_nested_values(self):
        manager = ConversationManager()

        profile = manager._sanitize_profile({
            "bank-account-number": "1234567890123456",
            "nested": {
                "account_number": "1234567890123456",
                "note": "reference 1234567890123456",
                "reference_id": 1234567890123456,
            },
            "items": [
                {"Bank Account Number": "1234567890123456"},
                1234567890123456,
            ],
            "annual_income": 120000000,
        })

        self.assertNotIn("bank-account-number", profile)
        self.assertNotIn("account_number", profile["nested"])
        self.assertIn("[BANK_ACCOUNT_REDACTED]", profile["nested"]["note"])
        self.assertEqual(profile["nested"]["reference_id"], "[BANK_ACCOUNT_REDACTED]")
        self.assertNotIn("Bank Account Number", profile["items"][0])
        self.assertEqual(profile["items"][1], "[BANK_ACCOUNT_REDACTED]")
        self.assertEqual(profile["annual_income"], 120000000)

    def test_tts_scrubs_account_numbers_before_provider_request(self):
        service = TextToSpeechService()

        with patch("services.text_to_speech.gTTS") as gtts:
            gtts.return_value.write_to_fp.side_effect = lambda output: output.write(b"audio")
            service.generate_audio_base64("Account: 1234-5678-9012-3456")

        provider_text = gtts.call_args.kwargs["text"]
        self.assertIn("[BANK_ACCOUNT_REDACTED]", provider_text)
        self.assertNotIn("1234-5678-9012-3456", provider_text)

    def test_translation_failure_notice_is_deterministic_without_network(self):
        translator = MultilingualTranslator()
        text = f"Privacy test text {hashlib.sha256(b'fixed').hexdigest()}"

        with patch.object(translator, "_translate_gtx_api", return_value=""), patch.object(
            translator,
            "_translate_google_lib",
            return_value="",
        ), patch.object(
            translator,
            "_translate_mymemory_lib",
            return_value="",
        ):
            translated = translator.translate_from_english(text, "kn")
            translated_again = translator.translate_from_english(translated, "kn")

        notice = translator.TRANSLATION_WARNING_NOTICES["kn"]
        self.assertEqual(translated.count(notice), 1)
        self.assertEqual(translated_again.count(notice), 1)

    def test_database_exception_details_are_not_logged(self):
        manager = ConversationManager()
        session = manager._default_session_dict("session-id", client_id="owner")
        fake_db = _FakeDatabase(commit_error="PRIVATE_TEST_MARKER")

        with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
            with self.assertLogs("SevaAI.ConversationManager", level="WARNING") as captured:
                manager._persist_session_state(session)

        self.assertNotIn("PRIVATE_TEST_MARKER", "\n".join(captured.output))

    def test_uncaught_database_errors_return_generic_response(self):
        error = OperationalError(
            "SELECT * FROM records WHERE value = ?",
            {"value": "PRIVATE_TEST_MARKER"},
            RuntimeError("PRIVATE_TEST_MARKER"),
        )

        with self.assertLogs("SevaAI.Database", level="ERROR") as captured:
            response = asyncio.run(handle_database_error(self._request("http"), error))

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("PRIVATE_TEST_MARKER", response.body.decode("utf-8"))
        self.assertNotIn("PRIVATE_TEST_MARKER", "\n".join(captured.output))

    def test_new_session_ids_have_high_entropy_shape(self):
        session_id = ConversationManager._new_session_id()

        self.assertTrue(session_id.startswith("sess_"))
        self.assertGreaterEqual(len(session_id), 40)

    def test_cached_session_is_not_reused_by_another_owner(self):
        manager = ConversationManager()
        existing_id = "sess_existing"
        manager.sessions[existing_id] = manager._default_session_dict(
            existing_id,
            client_id="owner-one",
        )
        fake_db = _FakeDatabase()

        with patch.object(manager, "_load_session_from_db", return_value=None):
            with patch.object(manager, "_persist_session_state"):
                with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
                    session = manager.get_or_create_session(existing_id, client_id="owner-two")

        self.assertNotEqual(session["session_id"], existing_id)
        self.assertEqual(session["client_id"], "owner-two")
        self.assertEqual(manager.sessions[existing_id]["client_id"], "owner-one")

    def test_legacy_default_session_is_not_loaded_by_anonymous_owner(self):
        manager = ConversationManager()
        fake_db = _FakeDatabase(SimpleNamespace(client_id="default"))

        with patch.object(manager, "_persist_session_state"):
            with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
                session = manager.get_or_create_session("sess_legacy", client_id="owner-one")

        self.assertNotEqual(session["session_id"], "sess_legacy")
        self.assertEqual(session["client_id"], "owner-one")

    def test_reset_rejects_a_different_owner_without_mutating_cache(self):
        manager = ConversationManager()
        session_id = "sess_owned"
        manager.sessions[session_id] = manager._default_session_dict(
            session_id,
            client_id="owner-one",
        )

        reset = manager.reset_session(session_id, client_id="owner-two")

        self.assertFalse(reset)
        self.assertEqual(manager.sessions[session_id]["client_id"], "owner-one")

    def test_owner_can_reset_their_session(self):
        manager = ConversationManager()
        session_id = "sess_owned"
        manager.sessions[session_id] = manager._default_session_dict(
            session_id,
            client_id="owner-one",
            language="kn",
        )
        db_session = SimpleNamespace(
            client_id="owner-one",
            title="Old title",
            context_json={"old": "context"},
            updated_at=None,
        )

        with patch("pipeline.conversation_manager.SessionLocal", return_value=_FakeDatabase(db_session)):
            reset = manager.reset_session(session_id, client_id="owner-one")

        self.assertTrue(reset)
        self.assertEqual(manager.sessions[session_id]["client_id"], "owner-one")
        self.assertEqual(manager.sessions[session_id]["language"], "kn")
        self.assertEqual(db_session.title, "New Conversation")
        self.assertEqual(db_session.context_json, {})


if __name__ == "__main__":
    unittest.main()
