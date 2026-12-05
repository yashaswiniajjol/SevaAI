import re
import time
import secrets
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from database.database import SessionLocal
from database.models import ChatSession, ChatMessage
from pipeline.pii_scrubber import pii_scrubber

logger = logging.getLogger("SevaAI.ConversationManager")

SENSITIVE_PROFILE_KEYS = {
    "aadhaar",
    "aadhaarnumber",
    "phone",
    "phonenumber",
    "mobile",
    "mobilenumber",
    "pan",
    "pannumber",
    "pancard",
    "email",
    "emailaddress",
    "bankaccount",
    "bankaccountnumber",
    "bankaccountno",
    "account",
    "accountnumber",
    "accountno",
}
SAFE_NUMERIC_PROFILE_KEYS = {
    "age",
    "income",
    "annualincome",
    "landholdinghectares",
    "landareahectares",
    "householdsize",
    "familysize",
    "childrencount",
}

INDIAN_STATE_ALIASES = {
    "andhra pradesh": "Andhra Pradesh",
    "andhra": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh",
    "assam": "Assam",
    "bihar": "Bihar",
    "chhattisgarh": "Chhattisgarh",
    "chattisgarh": "Chhattisgarh",
    "goa": "Goa",
    "gujarat": "Gujarat",
    "haryana": "Haryana",
    "himachal pradesh": "Himachal Pradesh",
    "jharkhand": "Jharkhand",
    "karnataka": "Karnataka",
    "kerala": "Kerala",
    "madhya pradesh": "Madhya Pradesh",
    "mp": "Madhya Pradesh",
    "maharashtra": "Maharashtra",
    "manipur": "Manipur",
    "meghalaya": "Meghalaya",
    "mizoram": "Mizoram",
    "nagaland": "Nagaland",
    "odisha": "Odisha",
    "orissa": "Odisha",
    "punjab": "Punjab",
    "rajasthan": "Rajasthan",
    "sikkim": "Sikkim",
    "tamil nadu": "Tamil Nadu",
    "tamilnadu": "Tamil Nadu",
    "telangana": "Telangana",
    "tripura": "Tripura",
    "uttar pradesh": "Uttar Pradesh",
    "up": "Uttar Pradesh",
    "uttarakhand": "Uttarakhand",
    "uttaranchal": "Uttarakhand",
    "telengana": "Telangana",
    "west bengal": "West Bengal",
    "andaman and nicobar islands": "Andaman and Nicobar Islands",
    "andaman & nicobar islands": "Andaman and Nicobar Islands",
    "andaman and nicobar": "Andaman and Nicobar Islands",
    "andaman nicobar islands": "Andaman and Nicobar Islands",
    "andaman nicobar": "Andaman and Nicobar Islands",
    "andaman & nicobar": "Andaman and Nicobar Islands",
    "chandigarh": "Chandigarh",
    "dadra and nagar haveli and daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
    "dadra & nagar haveli and daman & diu": "Dadra and Nagar Haveli and Daman and Diu",
    "dadra nagar haveli": "Dadra and Nagar Haveli and Daman and Diu",
    "dadra nagar haveli and daman diu": "Dadra and Nagar Haveli and Daman and Diu",
    "daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
    "daman & diu": "Dadra and Nagar Haveli and Daman and Diu",
    "delhi": "Delhi",
    "nct of delhi": "Delhi",
    "new delhi": "Delhi",
    "jammu and kashmir": "Jammu and Kashmir",
    "jammu & kashmir": "Jammu and Kashmir",
    "jammu kashmir": "Jammu and Kashmir",
    "jammu-kashmir": "Jammu and Kashmir",
    "j&k": "Jammu and Kashmir",
    "ladakh": "Ladakh",
    "lakshadweep": "Lakshadweep",
    "puducherry": "Puducherry",
    "pondicherry": "Puducherry",
    "ಕರ್ನಾಟಕ": "Karnataka",
    "ಕರ್ನಾಟಕದ": "Karnataka",
    "ತಮಿಳುನಾಡು": "Tamil Nadu",
    "ಕೇರಳ": "Kerala",
    "ಆಂಧ್ರಪ್ರದೇಶ": "Andhra Pradesh",
    "ಆಂಧ್ರ": "Andhra Pradesh",
    "ತೆಲಂಗಾಣ": "Telangana",
    "ಮಹಾರಾಷ್ಟ್ರ": "Maharashtra",
    "महाराष्ट्र": "Maharashtra",
    "कर्नाटक": "Karnataka",
    "तमिलनाडु": "Tamil Nadu",
    "उत्तर प्रदेश": "Uttar Pradesh",
    "बिहार": "Bihar",
    "केरल": "Kerala",
    "राजस्थान": "Rajasthan",
    "मध्य प्रदेश": "Madhya Pradesh",
    "पंजाब": "Punjab",
    "गुजरात": "Gujarat",
    "தமிழ்நாடு": "Tamil Nadu",
    "கர்நாடகா": "Karnataka",
}

PERSONAL_INCOME_PATTERN = re.compile(
    r"\b(?:my|our)\s+(?:(?:annual|yearly)\s+)?"
    r"(?:(?:family|household)(?:'s)?\s+)?income\b|"
    r"\b(?:my|our)\s+(?:family|household)(?:'s)?\s+"
    r"(?:(?:annual|yearly)\s+)?income\b",
    re.IGNORECASE,
)
INCOME_ZERO_PATTERN = re.compile(
    r"^\s*(?:(?:is|of|around|about|approximately|roughly)\s+|:\s*)?"
    r"(?:₹|rs\.?|inr)?\s*(?:zero|nil|ಶೂನ್ಯ|ಸೊನ್ನೆ|शून्य|பூஜ்ஜியம்|பூஜ்யம்|പൂജ്യം)"
    r"(?:\s*(?:per\s+year|per\s+annum|annually|yearly))?[.!]?\s*$",
    re.IGNORECASE,
)
INCOME_AMOUNT_PATTERN = re.compile(
    r"^\s*(?:(?:is|of|around|about|approximately|roughly)\s+|:\s*)?"
    r"(?:₹|rs\.?|inr)?\s*(?P<amount>\d[\d,]*(?:\.\d+)?)\s*"
    r"(?P<unit>lakhs?|lacs?|lac|l\b|ಲಕ್ಷ|लाख|லட்சம்)?"
    r"(?:\s*(?:per\s+year|per\s+annum|annually|yearly))?[.!]?\s*$",
    re.IGNORECASE,
)


class SessionContextExpiryError(RuntimeError):
    """Raised when expired session context cannot be cleared durably."""


class ConversationManager:
    """
    Context-Aware Persistent Conversation & Profile State Manager.
    Maintains both:
      1. Durable SQLite persistence (ChatSession + ChatMessage) scoped per client_id
         so conversations, titles, selected language, and structured context survive
         browser refreshes and server restarts.
      2. Compact in-memory short-term context (last 10 turns + structured context)
         sent to the LLM and RAG pipeline.
    Enforces privacy by scrubbing PII before persistence and filtering sensitive profile fields.
    """

    def __init__(self, ttl_seconds: int = 7200):
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def _new_session_id() -> str:
        return f"sess_{secrets.token_urlsafe(32)}"

    def _cleanup_expired(self):
        """Lazily clears expired context on access; transcript rows are retained."""
        now = time.time()
        expired_ids = [
            sid for sid, s in self.sessions.items()
            if now - s.get("last_active", now) > self.ttl_seconds
        ]
        for sid in expired_ids:
            session = self.sessions[sid]
            self._clear_expired_context_from_db(
                sid,
                session.get("client_id") or "default",
            )
            del self.sessions[sid]

    @staticmethod
    def _clear_expired_context(db, db_session) -> float:
        context_started_at = time.time()
        try:
            db_session.title = "New Conversation"
            db_session.context_json = {"context_started_at": context_started_at}
            db_session.updated_at = datetime.now(timezone.utc)
            db.commit()
        except Exception as error:
            db.rollback()
            logger.warning(
                "Failed to clear expired chat context (%s)",
                type(error).__name__,
            )
            raise SessionContextExpiryError(
                "Unable to clear expired chat context"
            ) from None
        return context_started_at

    def _clear_expired_context_from_db(self, session_id: str, client_id: str) -> None:
        db = SessionLocal()
        try:
            db_session = db.query(ChatSession).filter(
                ChatSession.id == session_id,
                ChatSession.client_id == client_id,
            ).first()
            if db_session:
                self._clear_expired_context(db, db_session)
        except SessionContextExpiryError:
            raise
        except Exception as error:
            db.rollback()
            logger.warning(
                "Failed to clear expired chat context (%s)",
                type(error).__name__,
            )
            raise SessionContextExpiryError(
                "Unable to clear expired chat context"
            ) from None
        finally:
            db.close()

    def _db_session_is_expired(self, db_session, now=None) -> bool:
        now = now or datetime.now(timezone.utc)
        last_active = db_session.updated_at or db_session.created_at
        if last_active and last_active.tzinfo is None:
            last_active = last_active.replace(tzinfo=timezone.utc)
        return bool(
            last_active
            and (now - last_active).total_seconds() > self.ttl_seconds
        )

    @staticmethod
    def _income_amount_value(income_text: str) -> Optional[int]:
        if INCOME_ZERO_PATTERN.fullmatch(income_text):
            return 0

        match = INCOME_AMOUNT_PATTERN.fullmatch(income_text)
        if not match:
            return None
        try:
            amount = float(match.group("amount").replace(",", ""))
        except ValueError:
            return None

        unit = (match.group("unit") or "").casefold()
        if unit in {"lakh", "lakhs", "lac", "lacs", "l", "ಲಕ್ಷ", "लाख", "லட்சம்"}:
            amount *= 100000
        return int(amount)

    @classmethod
    def income_answer_is_ambiguous(
        cls,
        text: str,
        pending_question: Optional[str],
    ) -> bool:
        if pending_question not in {"ASK_INCOME", "ASK_ANNUAL_INCOME"}:
            return False

        income_match = PERSONAL_INCOME_PATTERN.search(text or "")
        income_text = (text or "")[income_match.end():] if income_match else text or ""
        income_text = re.split(r"[!?;\n]|\.(?=\s|$)", income_text, maxsplit=1)[0]
        if cls._income_amount_value(income_text.strip()) is not None:
            return False

        return bool(
            re.search(
                r"\d|₹|\b(?:rs\.?|inr|lakh|lakhs|lac|lacs|thousand|"
                r"zero|nil|ಶೂನ್ಯ|ಸೊನ್ನೆ|शून्य|பூஜ்ஜியம்|பூஜ்யம்|പൂജ്യം)\b",
                text or "",
                re.IGNORECASE,
            )
        )

    def _default_session_dict(self, session_id: str, client_id: str = "default", language: str = "en", category: str = "all") -> Dict[str, Any]:
        return {
            "session_id": session_id,
            "client_id": client_id or "default",
            "title": "New Conversation",
            "language": language or "en",
            "category": category or "all",
            "current_topic": None,
            "history": [],
            "user_profile": {},
            "scheme_eligibility_inputs": {},
            "last_discussed_scheme": None,
            "recommended_schemes": [],
            "pending_question": None,
            "pending_topic": None,
            "pending_flow": None,
            "student_search_query": None,
            "guided_search_query": None,
            "previous_questions": [],
            "last_intent": None,
            "context_started_at": time.time(),
            "created_at": time.time(),
            "last_active": time.time()
        }

    def _sanitize_profile(self, profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if not isinstance(profile, dict):
            return {}

        def sanitize(value: Any, normalized_key: str = "") -> Any:
            if isinstance(value, dict):
                sanitized = {}
                for key, nested_value in value.items():
                    nested_key = re.sub(r"[^a-z0-9]", "", str(key).lower())
                    if nested_key not in SENSITIVE_PROFILE_KEYS:
                        sanitized[key] = sanitize(nested_value, nested_key)
                return sanitized
            if isinstance(value, list):
                return [sanitize(item, normalized_key) for item in value]
            if isinstance(value, str):
                return pii_scrubber.scrub(value)[0]
            if isinstance(value, int) and not isinstance(value, bool):
                numeric_text = str(value)
                if (
                    normalized_key not in SAFE_NUMERIC_PROFILE_KEYS
                    and re.fullmatch(r"\d{9,18}", numeric_text)
                ):
                    return pii_scrubber.scrub(numeric_text)[0]
            if isinstance(value, float) and value.is_integer():
                numeric_text = format(value, ".0f")
                if (
                    normalized_key not in SAFE_NUMERIC_PROFILE_KEYS
                    and re.fullmatch(r"\d{9,18}", numeric_text)
                ):
                    return pii_scrubber.scrub(numeric_text)[0]
            return value

        return sanitize(profile)

    def _build_title(self, text: str) -> str:
        scrubbed, _ = pii_scrubber.scrub(text or "")
        cleaned = re.sub(r'\s+', ' ', scrubbed).strip()
        if not cleaned:
            return "New Conversation"
        if len(cleaned) > 56:
            return cleaned[:53].rstrip() + "..."
        return cleaned

    def _load_session_from_db(self, session_id: str, client_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        db = SessionLocal()
        try:
            db_sess = db.query(ChatSession).filter(ChatSession.id == session_id).first()
            if not db_sess:
                return None
            if client_id is not None and db_sess.client_id != client_id:
                return None

            ctx = db_sess.context_json if isinstance(db_sess.context_json, dict) else {}
            now = datetime.now(timezone.utc)
            if self._db_session_is_expired(db_sess, now):
                context_started_at = self._clear_expired_context(db, db_sess)
                sess_dict = self._default_session_dict(
                    session_id=db_sess.id,
                    client_id=db_sess.client_id,
                    language=db_sess.language or "en",
                    category=db_sess.category or "all",
                )
                sess_dict["title"] = "New Conversation"
                sess_dict["context_started_at"] = context_started_at
                return sess_dict

            context_started_at = ctx.get("context_started_at")
            try:
                context_started_at = float(context_started_at)
            except (TypeError, ValueError):
                created_at = db_sess.created_at or now
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=timezone.utc)
                context_started_at = created_at.timestamp()

            msgs = db.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.id.asc()).all()
            short_history = [
                {
                    "role": "user" if m.sender == "user" else "assistant",
                    "text": m.text,
                    "timestamp": m.created_at.timestamp() if m.created_at else time.time()
                }
                for m in msgs[-16:]
                if m.created_at
                and (
                    m.created_at.replace(tzinfo=timezone.utc)
                    if m.created_at.tzinfo is None
                    else m.created_at
                ).timestamp() >= context_started_at
            ]

            sess_dict = self._default_session_dict(
                session_id=db_sess.id,
                client_id=db_sess.client_id,
                language=db_sess.language or "en",
                category=db_sess.category or "all",
            )
            sess_dict["title"] = db_sess.title or "New Conversation"
            sess_dict["history"] = short_history
            sess_dict["current_topic"] = ctx.get("current_topic")
            sess_dict["user_profile"] = self._sanitize_profile(ctx.get("user_profile"))
            sess_dict["scheme_eligibility_inputs"] = ctx.get("scheme_eligibility_inputs", {})
            sess_dict["last_discussed_scheme"] = ctx.get("last_discussed_scheme")
            sess_dict["recommended_schemes"] = ctx.get("recommended_schemes", [])
            sess_dict["pending_question"] = ctx.get("pending_question")
            sess_dict["pending_topic"] = ctx.get("pending_topic")
            sess_dict["pending_flow"] = ctx.get("pending_flow")
            sess_dict["student_search_query"] = ctx.get("student_search_query")
            sess_dict["guided_search_query"] = ctx.get("guided_search_query")
            sess_dict["previous_questions"] = ctx.get("previous_questions", [])
            sess_dict["last_intent"] = ctx.get("last_intent")
            sess_dict["context_started_at"] = context_started_at
            return sess_dict
        except SessionContextExpiryError:
            raise
        except Exception as e:
            logger.warning("Failed to load chat session from DB (%s)", type(e).__name__)
            return None
        finally:
            db.close()

    def _persist_session_state(self, session: Dict[str, Any]) -> None:
        db = SessionLocal()
        try:
            sid = session["session_id"]
            db_sess = db.query(ChatSession).filter(ChatSession.id == sid).first()
            ctx = {
                "current_topic": session.get("current_topic"),
                "user_profile": self._sanitize_profile(session.get("user_profile")),
                "scheme_eligibility_inputs": session.get("scheme_eligibility_inputs", {}),
                "last_discussed_scheme": session.get("last_discussed_scheme"),
                "recommended_schemes": session.get("recommended_schemes", []),
                "pending_question": session.get("pending_question"),
                "pending_topic": session.get("pending_topic"),
                "pending_flow": session.get("pending_flow"),
                "student_search_query": session.get("student_search_query"),
                "guided_search_query": session.get("guided_search_query"),
                "previous_questions": session.get("previous_questions", [])[-20:],
                "last_intent": session.get("last_intent"),
                "context_started_at": session.get("context_started_at", time.time()),
            }
            now_dt = datetime.now(timezone.utc)
            if not db_sess:
                db_sess = ChatSession(
                    id=sid,
                    client_id=session.get("client_id") or "default",
                    title=session.get("title") or "New Conversation",
                    language=session.get("language") or "en",
                    category=session.get("category") or "all",
                    context_json=ctx,
                    created_at=now_dt,
                    updated_at=now_dt,
                )
                db.add(db_sess)
            else:
                db_sess.title = session.get("title") or db_sess.title
                db_sess.language = session.get("language") or db_sess.language
                db_sess.category = session.get("category") or db_sess.category
                db_sess.context_json = ctx
                db_sess.updated_at = now_dt
            db.commit()
        except Exception as e:
            db.rollback()
            logger.warning("Failed to persist session state (%s)", type(e).__name__)
        finally:
            db.close()

    def get_or_create_session(
        self,
        session_id: Optional[str] = None,
        language: str = "en",
        client_id: Optional[str] = None,
        category: str = "all"
    ) -> Dict[str, Any]:
        """Retrieves an existing session (memory or DB) or initializes a fresh one."""
        self._cleanup_expired()
        client_id = client_id.strip() if client_id else None
        owner_client_id = client_id or "default"
        requested_session_id = session_id

        if not session_id:
            session_id = self._new_session_id()

        if session_id in self.sessions:
            sess = self.sessions[session_id]
            if client_id is not None and sess.get("client_id") != client_id:
                session_id = self._new_session_id()
            else:
                sess["last_active"] = time.time()
                if language:
                    sess["language"] = language
                if category:
                    sess["category"] = category
                return sess

        loaded = self._load_session_from_db(session_id, client_id=client_id)
        if loaded:
            if language:
                loaded["language"] = language
            if category:
                loaded["category"] = category
            self.sessions[session_id] = loaded
            return loaded

        if client_id is not None and requested_session_id is not None:
            session_id = self._new_session_id()

        fresh = self._default_session_dict(session_id, client_id=owner_client_id, language=language, category=category)
        self.sessions[session_id] = fresh
        self._persist_session_state(fresh)
        return fresh

    def create_new_session(self, client_id: str = "default", language: str = "en", category: str = "all") -> Dict[str, Any]:
        session_id = self._new_session_id()
        fresh = self._default_session_dict(session_id, client_id=client_id or "default", language=language, category=category)
        self.sessions[session_id] = fresh
        self._persist_session_state(fresh)
        return fresh

    def reset_session(self, session_id: str, client_id: str) -> bool:
        """Clears the active context and transcript for an explicit user reset."""
        cached_session = self.sessions.get(session_id)
        if cached_session and cached_session.get("client_id") != client_id:
            return False
        db = SessionLocal()
        try:
            db_sess = db.query(ChatSession).filter(ChatSession.id == session_id).first()
            if db_sess and db_sess.client_id != client_id:
                return False
            if not cached_session and not db_sess:
                return False
            if db_sess:
                db.query(ChatMessage).filter(
                    ChatMessage.session_id == session_id
                ).delete()
                db_sess.title = "New Conversation"
                now = datetime.now(timezone.utc)
                db_sess.context_json = {"context_started_at": now.timestamp()}
                db_sess.updated_at = now
                db.commit()
            if cached_session:
                self.sessions[session_id] = self._default_session_dict(
                    session_id,
                    client_id=client_id,
                    language=cached_session.get("language", "en"),
                )
            return True
        except Exception as e:
            db.rollback()
            logger.warning("Failed to reset chat session (%s)", type(e).__name__)
            return False
        finally:
            db.close()

    def delete_session(self, session_id: str, client_id: str = "default") -> bool:
        if session_id in self.sessions:
            sess = self.sessions[session_id]
            if sess.get("client_id") != client_id:
                return False
            del self.sessions[session_id]

        db = SessionLocal()
        try:
            db_sess = db.query(ChatSession).filter(ChatSession.id == session_id).first()
            if not db_sess:
                return False
            if db_sess.client_id != client_id:
                return False
            db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
            db.delete(db_sess)
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            logger.warning("Failed to delete chat session (%s)", type(e).__name__)
            return False
        finally:
            db.close()

    def list_sessions(self, client_id: str = "default", limit: int = 30) -> List[Dict[str, Any]]:
        db = SessionLocal()
        try:
            query = db.query(ChatSession).filter(ChatSession.client_id == (client_id or "default")).order_by(ChatSession.updated_at.desc()).limit(limit)
            sessions = query.all()
            out = []
            for s in sessions:
                msg_count = db.query(ChatMessage).filter(ChatMessage.session_id == s.id).count()
                if msg_count == 0 and s.title == "New Conversation":
                    continue
                ctx = s.context_json if isinstance(s.context_json, dict) else {}
                active_scheme = ctx.get("last_discussed_scheme") or {}
                out.append({
                    "session_id": s.id,
                    "title": s.title or "New Conversation",
                    "language": s.language or "en",
                    "category": s.category or "all",
                    "active_scheme_name": active_scheme.get("scheme_name"),
                    "message_count": msg_count,
                    "updated_at": s.updated_at.isoformat() if s.updated_at else None,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                })
            return out
        except Exception as e:
            logger.warning("Failed to list chat sessions (%s)", type(e).__name__)
            return []
        finally:
            db.close()

    def get_session_history(self, session_id: str, client_id: str = "default") -> Optional[Dict[str, Any]]:
        db = SessionLocal()
        try:
            db_sess = db.query(ChatSession).filter(ChatSession.id == session_id).first()
            if not db_sess:
                return None
            if db_sess.client_id != client_id:
                return None

            if self._db_session_is_expired(db_sess):
                self._clear_expired_context(db, db_sess)
                cached_session = self.sessions.get(session_id)
                if cached_session and cached_session.get("client_id") == client_id:
                    del self.sessions[session_id]

            msgs = db.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.id.asc()).all()
            ctx = db_sess.context_json if isinstance(db_sess.context_json, dict) else {}
            return {
                "session_id": db_sess.id,
                "title": db_sess.title,
                "language": db_sess.language or "en",
                "category": db_sess.category or "all",
                "context": {
                    "current_topic": ctx.get("current_topic"),
                    "active_scheme": (ctx.get("last_discussed_scheme") or {}).get("scheme_name"),
                    "recommended_schemes": ctx.get("recommended_schemes", []),
                    "user_profile": self._sanitize_profile(ctx.get("user_profile")),
                },
                "messages": [
                    {
                        "id": m.id,
                        "client_message_id": m.client_message_id,
                        "sender": m.sender,
                        "text": m.text,
                        "language": m.language,
                        "intent": m.intent,
                        "sources": m.sources_json or [],
                        "eligibility_result": m.eligibility_json,
                        "followup_suggestions": m.followup_suggestions_json or [],
                        "retrieval_sufficient": m.retrieval_sufficient,
                        "top_similarity": float(m.top_similarity) if m.top_similarity is not None else 1.0,
                        "generation_mode": m.generation_mode,
                        "created_at": m.created_at.isoformat() if m.created_at else None,
                    }
                    for m in msgs
                ]
            }
        except Exception as e:
            logger.warning("Failed to fetch chat session history (%s)", type(e).__name__)
            return None
        finally:
            db.close()

    def record_turn(
        self,
        session_id: str,
        user_text: str,
        assistant_text: str,
        intent: str,
        pending_q: Optional[str] = None,
        sources: Optional[List[Dict[str, Any]]] = None,
        eligibility_result: Optional[Dict[str, Any]] = None,
        followup_suggestions: Optional[List[str]] = None,
        retrieval_sufficient: bool = True,
        top_similarity: float = 1.0,
        generation_mode: Optional[str] = None,
        language: Optional[str] = None,
        client_message_id: Optional[str] = None,
    ) -> None:
        """Records a completed dialogue turn in both short-term memory and persistent DB."""
        session = self.get_or_create_session(session_id)
        scrubbed_user, _ = pii_scrubber.scrub(user_text or "")
        scrubbed_assistant, _ = pii_scrubber.scrub(assistant_text or "")

        session["history"].append({"role": "user", "text": scrubbed_user, "timestamp": time.time()})
        session["history"].append({"role": "assistant", "text": scrubbed_assistant, "timestamp": time.time()})
        if len(session["history"]) > 24:
            session["history"] = session["history"][-24:]

        session["last_intent"] = intent
        session["pending_question"] = pending_q
        session["last_active"] = time.time()
        if language:
            session["language"] = language

        if scrubbed_user:
            session.setdefault("previous_questions", []).append(scrubbed_user)
            if len(session["previous_questions"]) > 20:
                session["previous_questions"] = session["previous_questions"][-20:]

            # Set a meaningful title on first substantive turn
            if (not session.get("title") or session.get("title") == "New Conversation") and intent not in ("GREETING", "RESET"):
                session["title"] = self._build_title(scrubbed_user)
            elif session.get("title") == "New Conversation" and len(session["history"]) <= 2:
                session["title"] = self._build_title(scrubbed_user)

        self._persist_session_state(session)

        # Persist user & assistant messages with duplicate protection
        db = SessionLocal()
        try:
            if client_message_id:
                dup = db.query(ChatMessage).filter(
                    ChatMessage.session_id == session_id,
                    ChatMessage.client_message_id == client_message_id
                ).first()
                if dup:
                    return

            now_dt = datetime.now(timezone.utc)
            lang = language or session.get("language", "en")

            user_msg = ChatMessage(
                session_id=session_id,
                client_message_id=client_message_id,
                sender="user",
                text=scrubbed_user,
                language=lang,
                intent=intent,
                created_at=now_dt,
            )
            bot_msg = ChatMessage(
                session_id=session_id,
                client_message_id=f"{client_message_id}_bot" if client_message_id else None,
                sender="bot",
                text=scrubbed_assistant,
                language=lang,
                intent=intent,
                sources_json=sources or [],
                eligibility_json=eligibility_result,
                followup_suggestions_json=followup_suggestions or [],
                retrieval_sufficient=retrieval_sufficient,
                top_similarity=str(top_similarity),
                generation_mode=generation_mode,
                created_at=now_dt,
            )
            db.add(user_msg)
            db.add(bot_msg)
            db.commit()
        except Exception as e:
            db.rollback()
            logger.warning("Failed to persist chat messages (%s)", type(e).__name__)
        finally:
            db.close()

    def update_profile(self, session_id: str, utterance: str) -> Dict[str, Any]:
        """
        Extracts citizen profile details (occupation, land, state, income, gender)
        from user utterance and merges into session profile.
        """
        session = self.get_or_create_session(session_id)
        profile = session.get("user_profile", {})
        extracted = self.extract_profile_from_text(utterance, profile, session.get("pending_question"))
        # If user explicitly changes occupation in a new turn, update cleanly without leaking old assumptions
        profile.update(self._sanitize_profile(extracted))
        session["user_profile"] = profile
        self._persist_session_state(session)
        return profile

    def clear_active_topic(self, session_id: str) -> None:
        """Starts a fresh conversational topic without discarding session profile details."""
        session = self.get_or_create_session(session_id)
        session["current_topic"] = None
        session["history"] = []
        session["scheme_eligibility_inputs"] = {}
        session["last_discussed_scheme"] = None
        session["recommended_schemes"] = []
        session["pending_question"] = None
        session["pending_topic"] = None
        session["pending_flow"] = None
        session["student_search_query"] = None
        session["guided_search_query"] = None
        session["previous_questions"] = []
        session["last_intent"] = None
        session["context_started_at"] = time.time()
        self._persist_session_state(session)

    def set_discussed_scheme(self, session_id: str, scheme_data: Dict[str, Any], also_add_recommended: bool = True) -> None:
        """Saves the active scheme and records it in recommended_schemes history."""
        session = self.get_or_create_session(session_id)
        session["last_discussed_scheme"] = scheme_data
        if also_add_recommended and scheme_data:
            self.mark_schemes_recommended(session_id, [scheme_data])
        else:
            self._persist_session_state(session)

    def mark_schemes_recommended(self, session_id: str, schemes_list: List[Dict[str, Any]]) -> None:
        session = self.get_or_create_session(session_id)
        rec = session.setdefault("recommended_schemes", [])
        seen_ids = {r.get("scheme_id") for r in rec if r.get("scheme_id") is not None}
        seen_names = {(r.get("scheme_name") or "").lower() for r in rec if r.get("scheme_name")}
        for s in schemes_list:
            sid = s.get("scheme_id")
            sname = s.get("scheme_name") or s.get("name")
            if sid is not None and sid in seen_ids:
                continue
            if sname and sname.lower() in seen_names:
                continue
            rec.append({
                "scheme_id": sid,
                "scheme_name": sname,
                "category": s.get("category")
            })
            if sid is not None:
                seen_ids.add(sid)
            if sname:
                seen_names.add(sname.lower())
        self._persist_session_state(session)

    def get_recommended_scheme_ids(self, session_id: str) -> List[int]:
        session = self.get_or_create_session(session_id)
        ids = []
        for r in session.get("recommended_schemes", []):
            if r.get("scheme_id") is not None:
                ids.append(int(r["scheme_id"]))
        active = session.get("last_discussed_scheme")
        if active and active.get("scheme_id") is not None and int(active["scheme_id"]) not in ids:
            ids.append(int(active["scheme_id"]))
        return ids

    def get_scheme_specific_profile(self, session_id: str, scheme_id: Optional[int], scheme_category: Optional[str] = None) -> Dict[str, Any]:
        """
        Builds an eligibility-safe profile for the target scheme without mixing
        unrelated occupation assumptions (e.g. farmer land rules vs student scholarships).
        """
        session = self.get_or_create_session(session_id)
        base = dict(session.get("user_profile", {}))
        per_scheme = session.get("scheme_eligibility_inputs", {}).get(str(scheme_id), {}) if scheme_id else {}
        merged = {**base, **per_scheme}

        cat_low = (scheme_category or "").lower()
        if "education" in cat_low:
            # Never carry farmer land-holding fields into education eligibility
            merged.pop("has_land", None)
            merged.pop("land_holding_hectares", None)
            merged.pop("land_acres", None)
        elif "women" in cat_low:
            merged.pop("has_land", None)
            merged.pop("land_holding_hectares", None)
            merged.pop("land_acres", None)
        elif "agriculture" in cat_low:
            merged.pop("education_goal", None)
            merged.pop("education_status", None)
            merged.pop("course", None)
        return merged

    def save_scheme_eligibility_input(self, session_id: str, scheme_id: int, data: Dict[str, Any]) -> None:
        session = self.get_or_create_session(session_id)
        per_scheme = session.setdefault("scheme_eligibility_inputs", {})
        per_scheme.setdefault(str(scheme_id), {}).update(self._sanitize_profile(data))
        self._persist_session_state(session)

    def extract_profile_from_text(self, text: str, existing_profile: Dict[str, Any], pending_question: Optional[str] = None) -> Dict[str, Any]:
        """
        Rule-based, accurate entity and circumstances extractor across
        English, Kannada, Hindi, and Tamil.
        Never fabricates details not mentioned.
        """
        extracted = {}
        t_low = text.lower()
        number_words = {
            "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5,
            "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5,
            "ஒன்று": 1, "இரண்டு": 2, "மூன்று": 3,
        }

        # 1. Occupation Extraction (only when stated by the user; allows explicit switch)
        if re.search(r'\b((my|our)\s+(father|dad|mother|mom|parent|husband|wife|brother|sister).{0,20}(farmer|cultivator)|father is a farmer)\b', t_low) or any(w in t_low for w in ["ತಂದೆ ರೈತ", "पिता किसान", "தந்தை விவசாயி"]):
            extracted["beneficiary_relation"] = "family"
        if re.search(
            r"\b(?:i am|i'm|i work as)\s+(?:a\s+|an\s+)?"
            r"(?:farmer|cultivator|agriculturist)\b|\bwe are farmers\b",
            t_low,
        ) or re.search(
            r"\b(?:i am|i'm)\s+(?:currently\s+)?farming\b",
            t_low,
        ) or any(w in t_low for w in ["ನಾನು ರೈತ", "ರೈತನಾಗಿ", "ರೈತನಾಗಿದ್ದೇನೆ", "ನಾನು ಕೃಷಿಕ", "मैं किसान", "मैं एक किसान", "நான் விவசாயி"]):
            extracted["occupation"] = "farmer"
        elif re.search(
            r"\b(?:i am|i'm)\s+(?:a\s+)?student\b|"
            r"\b(?:i am|i'm)\s+(?:currently\s+)?studying\b",
            t_low,
        ) or any(w in t_low for w in ["ನಾನು ವಿದ್ಯಾರ್ಥಿ", "ವಿದ್ಯಾರ್ಥಿಯಾಗಿ", "ನಾನು ಓದುತ್ತಿದ್ದೇನೆ", "मैं छात्र", "मैं विद्यार्थी", "நான் மாணவர்", "நான் மாணவன்"]):
            extracted["occupation"] = "student"
        elif pending_question == "ASK_OCCUPATION":
            occupation = re.sub(r"[\s.,!?]+", " ", t_low).strip()
            occupations = {
                "farmer": "farmer",
                "cultivator": "farmer",
                "agriculturist": "farmer",
                "student": "student",
                "worker": "worker",
                "laborer": "worker",
                "labourer": "worker",
                "artisan": "artisan",
                "weaver": "weaver",
                "unemployed": "unemployed",
                "homemaker": "homemaker",
                "home maker": "homemaker",
                "housewife": "homemaker",
                "ರೈತ": "farmer",
                "ವಿದ್ಯಾರ್ಥಿ": "student",
                "ಕಾರ್ಮಿಕ": "worker",
                "ಕಲಾವಿದ": "artisan",
                "ನೇಕಾರ": "weaver",
                "किसान": "farmer",
                "छात्र": "student",
                "मजदूर": "worker",
                "कारीगर": "artisan",
                "बुनकर": "weaver",
                "விவசாயி": "farmer",
                "மாணவர்": "student",
                "தொழிலாளர்": "worker",
                "நெசவாளர்": "weaver",
            }
            if occupation in occupations:
                extracted["occupation"] = occupations[occupation]

        # 1b. City extraction for nearby services
        city_map = {
            "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "mysuru": "Mysuru", "mysore": "Mysuru",
            "hubballi": "Hubballi", "hubli": "Hubballi", "mangaluru": "Mangaluru", "davanagere": "Davanagere",
            "chennai": "Chennai", "delhi": "Delhi", "mumbai": "Mumbai", "hyderabad": "Hyderabad", "pune": "Pune",
            "ಬೆಂಗಳೂರು": "Bengaluru", "ಮೈಸೂರು": "Mysuru", "ದಾವಣಗೆರೆ": "Davanagere",
            "मैसूर": "Mysuru", "चेन्नई": "Chennai", "दिल्ली": "Delhi"
        }
        for pattern, canonical in city_map.items():
            if pattern in t_low:
                extracted["city"] = canonical
                break

        # State names are profile facts only in a direct answer or an explicit
        # first-person location/study statement.
        def find_state_at_start(value: str) -> Optional[str]:
            for alias, canonical in sorted(
                INDIAN_STATE_ALIASES.items(),
                key=lambda item: len(item[0]),
                reverse=True,
            ):
                if re.match(
                    r"^\s*(?:(?:the\s+)?state\s+of\s+)?"
                    + re.escape(alias)
                    + r"(?!\w)",
                    value,
                    re.IGNORECASE,
                ):
                    return canonical
            return None

        direct_state_answer = re.sub(r"[\s.,!?]+", " ", t_low).strip()
        if pending_question == "ASK_STATE":
            state = INDIAN_STATE_ALIASES.get(direct_state_answer)
            if state:
                extracted["state"] = state

        if "state" not in extracted:
            state_context = re.search(
                r"\b(?:i\s+(?:live|reside|study)\s+in|"
                r"i\s+am\s+(?:living|residing|studying)\s+in|"
                r"i\s+am\s+from|i'm\s+from|i\s+am\s+in|i'm\s+in|"
                r"(?:my|our)\s+(?:family|household)\s+"
                r"(?:live|lives|reside|resides|study|studies)\s+in|"
                r"(?:my|our)\s+(?:family|household)\s+is\s+from|"
                r"my\s+(?:home\s+)?state\s+is|"
                r"we\s+(?:live|reside|study)\s+in|our\s+state\s+is)\s+",
                t_low,
            )
            if state_context:
                state_text = t_low[state_context.end():]
                state = find_state_at_start(state_text)
                if state:
                    extracted["state"] = state

        # 2b. Explicit age statements only; a bare number is accepted only when requested.
        age_match = re.search(
            r"\b(?:(?:i am|i'm)\s+(?:aged\s+)?|my age is\s*)(\d{1,3})"
            r"\s*(?:years?|yrs?)?(?:\s+old)?\b",
            t_low,
        )
        if not age_match:
            age_match = re.search(
                r"(?:ನನಗೆ|ನನ್ನ\s*ವಯಸ್ಸು)\s*(\d{1,3})\s*(?:ವರ್ಷ|ವಯಸ್ಸು)",
                text,
            ) or re.search(
                r"(?:मेरी\s*उम्र|मैं)\s*(\d{1,3})\s*(?:साल|वर्ष)",
                text,
            ) or re.search(
                r"(?:எனக்கு|என்\s*வயது)\s*(\d{1,3})\s*(?:வயது|ஆண்டு)",
                text,
            )
        if age_match:
            age = int(age_match.group(1))
            if 0 <= age <= 120:
                extracted["age"] = age
        elif pending_question == "ASK_AGE":
            age_match = re.fullmatch(r"\s*(\d{1,3})\s*", text)
            if age_match and int(age_match.group(1)) <= 120:
                extracted["age"] = int(age_match.group(1))

        # A qualitative description is retained as stated, not converted to income.
        if re.search(
            r"\b(?:my|our)\s+(?:(?:family|household)(?:'s)?\s+)?"
            r"income\s+(?:is\s+)?low\b",
            t_low,
        ):
            extracted["income_level"] = "low"

        child_match = re.search(
            r"\b(?:i have|we have|my family has)\s+"
            r"(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
            r"(?:children|kids)\b",
            t_low,
        )
        if not child_match:
            child_match = re.search(
                r"(?:ನನಗೆ|ನಮ್ಮ\s*ಕುಟುಂಬದಲ್ಲಿ)\s*(\d{1,2}|ಒಂದು|ಎರಡು|ಮೂರು|ನಾಲ್ಕು|ಐದು)\s*(?:ಮಕ್ಕಳು|ಮಗು)",
                text,
            ) or re.search(
                r"(?:मेरे|हमारे\s*परिवार\s*में)\s*(\d{1,2}|एक|दो|तीन|चार|पाँच)\s*बच्चे",
                text,
            ) or re.search(
                r"(?:எனக்கு|எங்கள்\s*குடும்பத்தில்)\s*(\d{1,2}|ஒன்று|இரண்டு|மூன்று)\s*குழந்தைகள்",
                text,
            )
        if child_match:
            child_count = child_match.group(1)
            extracted["children_count"] = (
                int(child_count)
                if child_count.isdigit()
                else number_words.get(child_count)
            )

        # 3. Land Ownership & Holding
        if ("has_land" not in existing_profile and "land_holding_hectares" not in existing_profile) or pending_question in ["ASK_LAND_OWNERSHIP", "ASK_LAND_AREA"]:
            explicit_land_context = bool(re.search(
                r"\b(?:i|we)\s+(?:own|have)\b|\bmy\s+(?:agricultural\s+)?land\b",
                t_low,
            )) or any(w in t_low for w in [
                "ಸ್ವಂತ ಜಮೀನು", "ಜಮೀನಿದೆ", "खुद की जमीन", "நிலம் உள்ளது",
            ])
            if (
                re.search(r'\b(no land|landless|don\'t own|tenant|cultivate someone else|sharecropper)\b', t_low)
                or any(w in t_low for w in ["ಜಮೀನು ಇಲ್ಲ", "ಭೂಮಿ ಇಲ್ಲ", "भूमिहीन", "நிலம் இல்லை"])
                or (
                    pending_question == "ASK_LAND_OWNERSHIP"
                    and any(w in t_low for w in ["no", "ಇಲ್ಲ", "नहीं", "இல்லை"])
                )
            ):
                extracted["has_land"] = False
                extracted["land_holding_hectares"] = 0.0
            elif explicit_land_context or (
                pending_question == "ASK_LAND_OWNERSHIP"
                and any(w in t_low for w in ["yes", "ಹೌದು", "ಖಂಡಿತ", "हाँ", "ஆம்"])
            ):
                extracted["has_land"] = True

            match_acre = re.search(r'(\d+(?:\.\d+)?|\b(?:one|two|three|four|five|six|seven|eight|nine|ten)\b)\s*(?:acres?|ಎಕರೆ|एकड़|ஏக்கர்)', t_low)
            match_hec = re.search(r'(\d+(?:\.\d+)?)\s*(?:hectares?|ಹೆಕ್ಟೇರ್|हेक्टेयर|ஹெக்டேர்)', t_low)
            if not explicit_land_context and pending_question not in ["ASK_LAND_OWNERSHIP", "ASK_LAND_AREA"]:
                match_acre = None
                match_hec = None

            if match_acre:
                val_str = match_acre.group(1)
                val = number_words.get(val_str)
                if val is None:
                    try:
                        val = float(val_str)
                    except ValueError:
                        val = None
                if val is not None:
                    extracted["has_land"] = True
                    extracted["land_holding_hectares"] = round(val * 0.4047, 2)
                    extracted["land_acres"] = val
            elif match_hec:
                try:
                    val = float(match_hec.group(1))
                    extracted["has_land"] = True
                    extracted["land_holding_hectares"] = val
                except ValueError:
                    pass
            elif pending_question in ["ASK_LAND_OWNERSHIP", "ASK_LAND_AREA"]:
                for word, n in number_words.items():
                    if word in t_low:
                        extracted["has_land"] = True
                        extracted["land_holding_hectares"] = round(n * 0.4047, 2)
                        extracted["land_acres"] = n
                        break
                digit_match = re.search(r'\b(\d+(?:\.\d+)?)\b', t_low)
                if digit_match and "has_land" not in extracted:
                    d_val = float(digit_match.group(1))
                    if d_val < 50:
                        extracted["has_land"] = True
                        extracted["land_holding_hectares"] = round(d_val * 0.4047, 2)
                        extracted["land_acres"] = d_val

        # 4. Income Extraction: use a value only when the citizen identifies it
        # as their own/family income, or is answering a pending income question.
        personal_income = PERSONAL_INCOME_PATTERN.search(t_low)
        if personal_income:
            income_text = t_low[personal_income.end():]
        elif pending_question in ["ASK_INCOME", "ASK_ANNUAL_INCOME"]:
            income_text = t_low
        else:
            income_text = ""

        if income_text:
            income_text = re.split(
                r"[!?;\n]|\.(?=\s|$)",
                income_text,
                maxsplit=1,
            )[0]
            income_value = self._income_amount_value(income_text.strip())
            if income_value is not None:
                extracted["income"] = income_value

        # 5. Gender — only explicit first-person statements
        if re.search(r'\b(i am (a )?female|i am (a )?woman|i am a girl|i\'m (a )?(?:woman|female)|i\'m a girl)\b', t_low) or any(w in text for w in ["ನಾನು ಮಹಿಳೆ", "ನಾನು ಸ್ತ್ರೀ", "मैं महिला", "நான் பெண்"]):
            extracted["gender"] = "female"
        elif re.search(r'\b(i am (a )?male|i am (a )?man|i am a boy|i\'m (a )?(?:man|male)|i\'m a boy)\b', t_low) or any(w in text for w in ["ನಾನು ಪುರುಷ", "मैं पुरुष", "நான் ஆண்"]):
            extracted["gender"] = "male"

        if pending_question == "ASK_GENDER":
            gender_answer = re.sub(r"[\s.,!?]+", " ", t_low).strip()
            if gender_answer in {"female", "woman", "girl", "ಹೆಣ್ಣು", "ಮಹಿಳೆ", "महिला", "பெண்"}:
                extracted["gender"] = "female"
            elif gender_answer in {"male", "man", "boy", "ಪುರುಷ", "पुरुष", "ஆண்"}:
                extracted["gender"] = "male"

        if pending_question == "ASK_CROP":
            crop_answer = re.sub(r"[\s.,!?]+", " ", t_low).strip()
            if (
                crop_answer in {"yes", "ಹೌದು", "हाँ", "ஆம்"}
                or re.search(
                    r"\b(?:my|our)\s+crop\b.*\b(?:is\s+)?(?:notified|listed)\b",
                    crop_answer,
                )
            ):
                if re.search(r"\b(?:not|isn't|is not)\s+(?:officially\s+)?(?:notified|listed)\b", crop_answer):
                    extracted["has_notified_crop"] = False
                else:
                    extracted["has_notified_crop"] = True
            elif crop_answer in {"no", "ಇಲ್ಲ", "नहीं", "இல்லை"}:
                extracted["has_notified_crop"] = False

        # 5b. Social category is recorded only as a self-description or a
        # direct answer to a pending category question.
        category_pattern = r"(sc|st|obc|ews|general)"
        category_match = re.search(
            r"\b(?:my|our)\s+(?:social\s+)?(?:category|caste)\s+(?:is\s+)?"
            + category_pattern
            + r"\b|\b(?:i am|i'm|i belong to|i come under)\s+(?:an?\s+)?"
            + category_pattern
            + r"\b",
            t_low,
        )
        if not category_match and pending_question == "ASK_CATEGORY":
            category_match = re.fullmatch(
                r"\s*" + category_pattern + r"[\s.,!?]*",
                t_low,
            )
        if category_match:
            category = category_match.group(1) or category_match.group(2)
            extracted["category"] = (
                category.upper() if category != "general" else "General"
            )

        # 5c. Head of family in ration card
        if pending_question == "ASK_HEAD_OF_FAMILY" or "head of family" in t_low:
            if any(w in t_low for w in ["yes", "ಹೌದು", "ಸರಿ", "ಮುಖ್ಯಸ್ಥೆ", "ಹೆಡ್", "हाँ", "ஆம்"]):
                extracted["must_be_head_of_family"] = True
                extracted["is_head_of_family"] = True
            elif any(w in t_low for w in ["no", "ಇಲ್ಲ", "ಅಲ್ಲ", "नहीं", "இல்லை"]):
                extracted["must_be_head_of_family"] = False
                extracted["is_head_of_family"] = False

        # 5d. Taxpayer status
        if pending_question == "ASK_TAXPAYER" or "taxpayer" in t_low or "ಆದಾಯ ತೆರಿಗೆ" in t_low:
            if any(w in t_low for w in ["yes", "ಹೌದು", "ಪಾವತಿದಾರ", "हाँ", "ஆம்"]):
                extracted["is_taxpayer"] = True
            elif any(w in t_low for w in ["no", "ಇಲ್ಲ", "ಪಾವತಿಸಲ್ಲ", "ಅಲ್ಲ", "नहीं", "இல்லை"]):
                extracted["is_taxpayer"] = False

        # 6. Education / Course Extraction: avoid treating scheme descriptions
        # as facts about the citizen.
        education_context = bool(re.search(
            r"\b(?:i am|i'm)\s+(?:currently\s+)?"
            r"(?:studying|enrolled|pursuing|taking)\b|"
            r"\b(?:i study|i attend|my course is)\b|"
            r"\b(?:i am|i'm)\s+(?:currently\s+)?in\s+"
            r"(?:college|school|university)\b",
            t_low,
        )) or pending_question in ["ASK_COURSE", "ASK_EDUCATION"]
        grade_match = re.search(
            r"\b(?:class|grade|standard)\s*(1[0-2]|[1-9]|ten|eleven|twelve)\b"
            r"|\b(1[0-2]|[1-9])(?:st|nd|rd|th)\s*"
            r"(?:class|grade|standard)?\b",
            t_low,
        ) if education_context else None
        if grade_match:
            raw_grade = grade_match.group(1) or grade_match.group(2)
            grade = {"ten": "10", "eleven": "11", "twelve": "12"}.get(
                raw_grade,
                raw_grade.replace("th", ""),
            )
            extracted["education_status"] = ["school"]
            extracted["education_level"] = f"class_{grade}"
        elif education_context and re.search(
            r"\b(?:pu|puc|pre[\s-]?university|intermediate)\b",
            t_low,
        ):
            extracted["education_status"] = ["school"]
            extracted["education_level"] = "pu"
            extracted["course"] = "PUC"
        elif education_context and re.search(r'\b(degree|btech|be|bsc|bcom|ba|mbbs|diploma|iti|polytechnic|postgraduate|masters|higher\s*education)\b', t_low):
            for c in ["btech", "be", "bsc", "bcom", "ba", "mbbs", "diploma", "iti", "polytechnic", "degree", "postgraduate", "masters"]:
                if re.search(r'\b' + c + r'\b', t_low):
                    extracted["education_status"] = ["higher_education", "college"]
                    extracted["education_level"] = "higher_education"
                    extracted["course"] = c.upper()
                    break
        elif education_context and re.search(r'\b(college|university|higher\s+education)\b', t_low):
            extracted["education_status"] = ["higher_education", "college"]
            extracted["education_level"] = "college"
        elif education_context and re.search(r'\b(school|secondary\s+education)\b', t_low):
            extracted["education_status"] = ["school"]
            extracted["education_level"] = "school"

        return extracted


conversation_manager = ConversationManager()
