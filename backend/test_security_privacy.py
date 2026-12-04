import asyncio
import hashlib
import time
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import Request, Response
from sqlalchemy.exc import OperationalError

from database.models import ChatMessage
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
        self.delete_calls = 0

    def filter(self, *args, **kwargs):
        self.filters.append((args, kwargs))
        return self

    def first(self):
        return self.result

    def delete(self):
        self.delete_calls += 1
        return 0


class _FakeDatabase:
    def __init__(self, result=None, commit_error=None):
        self.query_result = _FakeQuery(result)
        self.queries = []
        self.commit_error = commit_error
        self.rollback_calls = 0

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
        self.rollback_calls += 1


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

    def test_reset_rejects_durable_session_owned_by_another_client(self):
        manager = ConversationManager()
        db_session = SimpleNamespace(
            id="sess_owned",
            client_id="owner-one",
            title="Private conversation",
            context_json={"user_profile": {"age": 42}},
            updated_at=None,
        )
        fake_db = _FakeDatabase(db_session)

        with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
            reset = manager.reset_session("sess_owned", client_id="owner-two")

        self.assertFalse(reset)
        self.assertEqual(fake_db.query_result.delete_calls, 0)
        self.assertEqual(db_session.title, "Private conversation")
        self.assertEqual(db_session.context_json, {"user_profile": {"age": 42}})

    def test_owner_can_reset_their_session(self):
        manager = ConversationManager()
        session_id = "sess_owned"
        manager.sessions[session_id] = manager._default_session_dict(
            session_id,
            client_id="owner-one",
            language="kn",
        )
        manager.sessions[session_id]["user_profile"] = {"age": 35}
        manager.sessions[session_id]["pending_question"] = "ASK_INCOME"
        manager.sessions[session_id]["pending_flow"] = "ELIGIBILITY_FLOW"
        manager.sessions[session_id]["history"] = [{"role": "user", "text": "old"}]
        db_session = SimpleNamespace(
            client_id="owner-one",
            title="Old title",
            context_json={"old": "context"},
            updated_at=None,
        )
        fake_db = _FakeDatabase(db_session)

        with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
            reset = manager.reset_session(session_id, client_id="owner-one")

        self.assertTrue(reset)
        self.assertEqual(manager.sessions[session_id]["client_id"], "owner-one")
        self.assertEqual(manager.sessions[session_id]["language"], "kn")
        self.assertEqual(manager.sessions[session_id]["user_profile"], {})
        self.assertIsNone(manager.sessions[session_id]["pending_question"])
        self.assertIsNone(manager.sessions[session_id]["pending_flow"])
        self.assertEqual(manager.sessions[session_id]["history"], [])
        self.assertEqual(db_session.title, "New Conversation")
        self.assertEqual(set(db_session.context_json), {"context_started_at"})
        self.assertIn("context_started_at", db_session.context_json)
        self.assertEqual(fake_db.query_result.delete_calls, 1)
        self.assertIs(fake_db.queries[1][0][0], ChatMessage)
        transcript_filter = fake_db.query_result.filters[1][0][0]
        self.assertEqual(transcript_filter.left.key, "session_id")
        self.assertEqual(transcript_filter.right.value, session_id)

    def test_expired_session_clears_profile_without_deleting_transcript(self):
        manager = ConversationManager(ttl_seconds=60)
        db_session = SimpleNamespace(
            id="sess_expired",
            client_id="owner-one",
            title="Old conversation",
            language="en",
            category="all",
            context_json={
                "user_profile": {"age": 40, "state": "Maharashtra"},
                "last_discussed_scheme": {"scheme_name": "Old scheme"},
            },
            created_at=datetime.now(timezone.utc) - timedelta(hours=3),
            updated_at=datetime.now(timezone.utc) - timedelta(hours=3),
        )
        fake_db = _FakeDatabase(db_session)

        with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
            session = manager._load_session_from_db(
                "sess_expired",
                client_id="owner-one",
            )

        self.assertEqual(session["user_profile"], {})
        self.assertEqual(session["history"], [])
        self.assertIsNone(session["last_discussed_scheme"])
        self.assertNotIn("user_profile", db_session.context_json)
        self.assertEqual(fake_db.query_result.delete_calls, 0)
        self.assertEqual(len(fake_db.queries), 1)

    def test_cache_expiry_clears_durable_context_before_evicting_session(self):
        manager = ConversationManager(ttl_seconds=60)
        session_id = "sess_cached_expired"
        cached_session = manager._default_session_dict(
            session_id,
            client_id="owner-one",
        )
        cached_session["last_active"] = time.time() - 180
        cached_session["user_profile"] = {"age": 40, "state": "Goa"}
        manager.sessions[session_id] = cached_session

        db_session = SimpleNamespace(
            id=session_id,
            client_id="owner-one",
            title="Old conversation",
            context_json={
                "user_profile": {"age": 40, "state": "Goa"},
                "pending_flow": "ELIGIBILITY_FLOW",
            },
            updated_at=datetime.now(timezone.utc) - timedelta(hours=3),
        )
        fake_db = _FakeDatabase(db_session)

        with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
            manager._cleanup_expired()

        self.assertNotIn(session_id, manager.sessions)
        self.assertNotIn("user_profile", db_session.context_json)
        self.assertNotIn("pending_flow", db_session.context_json)
        self.assertIn("context_started_at", db_session.context_json)
        self.assertEqual(db_session.title, "New Conversation")
        self.assertEqual(fake_db.query_result.delete_calls, 0)
        self.assertEqual(len(fake_db.query_result.filters[0][0]), 2)

    def test_cache_expiry_does_not_evict_when_durable_clear_fails(self):
        manager = ConversationManager(ttl_seconds=60)
        session_id = "sess_cached_expired"
        cached_session = manager._default_session_dict(
            session_id,
            client_id="owner-one",
        )
        cached_session["last_active"] = time.time() - 180
        manager.sessions[session_id] = cached_session
        db_session = SimpleNamespace(
            id=session_id,
            client_id="owner-one",
            title="Old conversation",
            context_json={"user_profile": {"age": 40}},
            updated_at=datetime.now(timezone.utc) - timedelta(hours=3),
        )
        fake_db = _FakeDatabase(db_session, commit_error="database unavailable")

        with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
            with self.assertRaises(RuntimeError):
                manager._cleanup_expired()

        self.assertIn(session_id, manager.sessions)
        self.assertEqual(fake_db.rollback_calls, 1)
        self.assertEqual(fake_db.query_result.delete_calls, 0)

    def test_expired_history_hides_context_but_preserves_transcript(self):
        manager = ConversationManager(ttl_seconds=60)
        old_context = {
            "user_profile": {"age": 40, "state": "Goa"},
            "pending_question": "ASK_INCOME",
            "last_discussed_scheme": {"scheme_name": "Old scheme"},
        }
        db_session = SimpleNamespace(
            id="sess_history_expired",
            client_id="owner-one",
            title="Old conversation",
            language="en",
            category="all",
            context_json=old_context.copy(),
            created_at=datetime.now(timezone.utc) - timedelta(hours=3),
            updated_at=datetime.now(timezone.utc) - timedelta(hours=3),
        )
        transcript = [
            SimpleNamespace(
                id=1,
                client_message_id=None,
                sender="user",
                text="I live in Goa.",
                language="en",
                intent="PROFILE_UPDATE",
                sources_json=[],
                eligibility_json=None,
                followup_suggestions_json=[],
                retrieval_sufficient=True,
                top_similarity=1.0,
                generation_mode="local_template",
                created_at=datetime.now(timezone.utc),
            )
        ]

        class HistoryQuery:
            def __init__(self, rows):
                self.rows = rows
                self.filters = []
                self.ordering = ()

            def filter(self, *conditions):
                self.filters.extend(conditions)
                return self

            def first(self):
                return self.rows[0] if self.rows else None

            def order_by(self, *columns):
                self.ordering = columns
                return self

            def all(self):
                return self.rows

        class HistoryDatabase:
            def __init__(self):
                self.rollback_calls = 0
                self.delete_calls = 0

            def query(self, model):
                from database.models import ChatMessage, ChatSession

                if model is ChatSession:
                    return HistoryQuery([db_session])
                if model is ChatMessage:
                    return HistoryQuery(transcript)
                raise AssertionError(f"Unexpected model: {model}")

            def commit(self):
                pass

            def rollback(self):
                self.rollback_calls += 1

            def close(self):
                pass

        fake_db = HistoryDatabase()
        with patch("pipeline.conversation_manager.SessionLocal", return_value=fake_db):
            history = manager.get_session_history(
                "sess_history_expired",
                client_id="owner-one",
            )

        self.assertIsNotNone(history)
        self.assertEqual(history["context"]["user_profile"], {})
        self.assertIsNone(history["context"]["active_scheme"])
        self.assertEqual(len(history["messages"]), 1)
        self.assertEqual(history["messages"][0]["text"], "I live in Goa.")
        self.assertNotIn("user_profile", db_session.context_json)
        self.assertEqual(transcript[0].text, "I live in Goa.")
        self.assertEqual(fake_db.rollback_calls, 0)
        self.assertEqual(fake_db.delete_calls, 0)


if __name__ == "__main__":
    unittest.main()
