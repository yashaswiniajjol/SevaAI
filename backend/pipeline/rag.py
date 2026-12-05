
import hashlib
import os
import re
import numpy as np
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from database.models import Scheme, SchemeChunk
from config import settings


class RAGPipeline:
    """
    Hybrid RAG Retrieval Engine combining:
      - Dense SentenceTransformer cosine similarity
      - Lightweight fallback embeddings when SentenceTransformer is disabled
      - Multilingual/misspelling-tolerant keyword & synonym overlap
      - Metadata filtering & boosting
      - Conversation-based scheme exclusion
      - Scheme-level grouping and diversification

    Existing database embeddings are preserved when fallback mode is used.
    """

    SPELLING_NORMALIZATIONS = {
        "kissan": "kisan",
        "kisaan": "kisan",
        "skolarship": "scholarship",
        "scholership": "scholarship",
        "scholarshp": "scholarship",
        "vidyarthi": "student",
        "vidyalaxmi": "vidya lakshmi",
        "gruhalaxmi": "gruha lakshmi",
        "gruhalakshmi": "gruha lakshmi",
        "ayushmaan": "ayushman",
        "aayushman": "ayushman",
        "fasal bheema": "fasal bima",
        "fasalbima": "fasal bima",
        "raita": "farmer",
        "raitha": "farmer",
        "raitharige": "farmer",
        "vivasayi": "farmer",
        "yojane": "scheme",
        "yojana": "scheme",
        "thittam": "scheme",
        "dakale": "documents",
        "dastavez": "documents",
        "aavanangal": "documents",
    }

    FALLBACK_TOKEN_NORMALIZATIONS = {
        "farmers": "farmer",
        "students": "student",
        "schemes": "scheme",
        "documents": "document",
    }

    EXCLUSION_PHRASES = [
        r'\bapart\s+from\b',
        r'\bother\s+than\b',
        r'\bexcept\b',
        r'\bbesides\b',
        r'\binstead\s+of\b',
        r'\bwhat\s+else\b',
        r'\bany\s+other\b',
        r'\bdifferent\s+schemes?\b',
        r'\banother\s+schemes?\b',
        r'(ಬಿಟ್ಟರೆ|ಬೇರೆ|ಮತ್ತೆ\s+ಯಾವ|ಇನ್ನಾವ|ಇತರ)',
        r'(अलावा|छोड़कर|दूसरी|अन्य)',
        r'(தவிர|வேறு|மற்ற)',
    ]

    def __init__(self):
        self.model = None
        self._init_embedding_model()

    def _init_embedding_model(self):
        """
        Loads SentenceTransformer only when enabled through environment settings.

        Local development:
            RAG_USE_SENTENCE_TRANSFORMER defaults to true.

        Render:
            Set RAG_USE_SENTENCE_TRANSFORMER=false.
        """

        use_sentence_transformer = os.getenv(
            "RAG_USE_SENTENCE_TRANSFORMER", "true"
        ).strip().lower() in {"1", "true", "yes", "on"}

        if not use_sentence_transformer:
            print(
                "[RAG] SentenceTransformer disabled by configuration; "
                "using lightweight fallback."
            )
            self.model = None
            return

        try:
            from sentence_transformers import SentenceTransformer

            print(
                f"[RAG] Loading SentenceTransformer model: "
                f"{settings.EMBEDDING_MODEL}..."
            )

            self.model = SentenceTransformer(settings.EMBEDDING_MODEL)

            print("[RAG] Embedding model loaded successfully.")

        except Exception as e:
            print(
                f"[RAG] SentenceTransformer unavailable "
                f"({type(e).__name__}); using lightweight fallback."
            )
            self.model = None

    def preprocess_query(
        self,
        query: str,
        strip_scheme_names: Optional[List[str]] = None
    ) -> str:
        """Normalizes common misspellings and removes excluded scheme tokens."""

        q = (query or "").lower().strip()

        for bad, good in self.SPELLING_NORMALIZATIONS.items():
            q = re.sub(rf'\b{re.escape(bad)}\b', good, q)

        for pat in self.EXCLUSION_PHRASES:
            q = re.sub(pat, ' ', q, flags=re.IGNORECASE)

        if strip_scheme_names:
            for sname in strip_scheme_names:
                for token in re.split(r'[\s()\-/]+', sname.lower()):
                    if len(token) > 2 and token not in {
                        "scheme", "yojana", "pradhan",
                        "mantri", "india", "karnataka"
                    }:
                        q = re.sub(
                            rf'\b{re.escape(token)}\b',
                            ' ',
                            q
                        )

        q = re.sub(r'\s+', ' ', q).strip()

        return q or (query or "").strip()

    def compute_embedding(self, text: str) -> List[float]:
        """Computes a dense or lightweight fallback embedding."""

        if not text:
            return []

        if self.model is not None:
            emb = self.model.encode(
                text,
                convert_to_numpy=True
            )
            return emb.tolist()

        # Lightweight fallback for low-memory deployment.
        words = self._fallback_tokens(text)
        vocab_hash = [0.0] * 128

        for word in words:
            digest = hashlib.sha256(word.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:8], "big") % len(vocab_hash)
            vocab_hash[idx] += 1.0

        norm = np.linalg.norm(vocab_hash)

        if norm > 0:
            vocab_hash = [x / norm for x in vocab_hash]

        return vocab_hash

    @classmethod
    def _fallback_tokens(cls, text: str) -> List[str]:
        """Tokenizes fallback text and normalizes a small set of exact inflections."""
        return [
            cls.FALLBACK_TOKEN_NORMALIZATIONS.get(token, token)
            for token in re.findall(r"\w+", (text or "").casefold())
        ]

    def cosine_similarity(
        self,
        vec_a: List[float],
        vec_b: List[float]
    ) -> float:
        """Calculates cosine similarity between two vectors."""

        if (
            not isinstance(vec_a, list)
            or not isinstance(vec_b, list)
            or not vec_a
            or not vec_b
            or len(vec_a) != len(vec_b)
        ):
            return 0.0

        a = np.array(vec_a)
        b = np.array(vec_b)

        dot = np.dot(a, b)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return float(dot / (norm_a * norm_b))

    def _normalize_category(
        self,
        category: Optional[str]
    ) -> Optional[str]:

        if not category or category.lower() == "all":
            return None

        c_low = category.lower().strip()

        category_map = {
            "scholarship": "Education",
            "scholarships": "Education",
            "education": "Education",
            "student": "Education",
            "farmer": "Agriculture",
            "farmers": "Agriculture",
            "agriculture": "Agriculture",
            "women": "Women Welfare",
            "woman": "Women Welfare",
            "women welfare": "Women Welfare",
            "female": "Women Welfare",
            "health": "Health",
            "healthcare": "Health",
            "medical": "Health"
        }

        return category_map.get(c_low, category.strip())

    def _is_state_compatible(
        self,
        scheme: Scheme,
        user_state: Optional[str]
    ) -> float:
        """
        Returns a score adjustment based on scheme state metadata.
        """

        if not user_state:
            return 0.0

        rules = scheme.eligibility_rules or {}

        u_state = user_state.strip().lower()
        restricted_state = rules.get("state")
        allowed_states = rules.get("states_allowed")

        if restricted_state:
            if restricted_state.strip().lower() == u_state:
                return 0.12
            return -0.35

        if isinstance(allowed_states, list):
            low_list = [
                s.strip().lower()
                for s in allowed_states
            ]

            if u_state in low_list or "all" in low_list:
                return 0.10

            return -0.35

        if (
            isinstance(allowed_states, str)
            and allowed_states.upper() == "ALL"
        ):
            return 0.04

        return 0.0

    def retrieve(
        self,
        query: str,
        db: Session,
        top_k: int = None,
        category: Optional[str] = None,
        threshold: float = None,
        exclude_scheme_ids: Optional[List[int]] = None,
        exclude_scheme_names: Optional[List[str]] = None,
        user_profile: Optional[Dict[str, Any]] = None,
        max_schemes: int = 4,
        chunks_per_scheme: int = 2,
        preferred_section: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Retrieves relevant approved scheme chunks.

        In fallback mode, existing database embeddings are never overwritten.
        """

        top_k = top_k or settings.TOP_K

        threshold = (
            threshold
            if threshold is not None
            else settings.SIMILARITY_THRESHOLD
        )

        exclude_ids = {
            int(i)
            for i in (exclude_scheme_ids or [])
            if i is not None
        }

        exclude_names_low = {
            n.lower().strip()
            for n in (exclude_scheme_names or [])
            if n
        }

        user_profile = user_profile or {}

        if not query or not query.strip():
            return {
                "is_sufficient": False,
                "chunks": [],
                "top_similarity": 0.0,
                "schemes_matched": [],
                "all_excluded": False
            }

        clean_query = self.preprocess_query(
            query,
            strip_scheme_names=exclude_scheme_names
        )

        query_vec = self.compute_embedding(clean_query)

        cat_norm = self._normalize_category(category)

        # Query approved scheme chunks from database.
        base_q = (
            db.query(SchemeChunk, Scheme)
            .join(
                Scheme,
                SchemeChunk.scheme_id == Scheme.id
            )
            .filter(
                SchemeChunk.verification_status == "approved"
            )
            .filter(
                Scheme.verification_status == "approved"
            )
            .filter(
                Scheme.active_status == True
            )
        )

        results = (
            base_q.filter(
                Scheme.category.ilike(f"%{cat_norm}%")
            ).all()
            if cat_norm
            else base_q.all()
        )

        had_candidates_before_exclusion = len(results) > 0

        # Apply scheme-level exclusions.
        filtered_results = []

        for chunk, scheme in results:

            if scheme.id in exclude_ids:
                continue

            if any(
                en in scheme.name.lower()
                for en in exclude_names_low
            ):
                continue

            filtered_results.append((chunk, scheme))

        # Broaden search only if the requested category has no schemes.
        if (
            not filtered_results
            and cat_norm
            and not had_candidates_before_exclusion
        ):

            all_res = base_q.all()

            filtered_results = [
                (c, s)
                for c, s in all_res
                if (
                    s.id not in exclude_ids
                    and not any(
                        en in s.name.lower()
                        for en in exclude_names_low
                    )
                )
            ]

        if not filtered_results:
            return {
                "is_sufficient": False,
                "chunks": [],
                "top_similarity": 0.0,
                "schemes_matched": [],
                "all_excluded": (
                    had_candidates_before_exclusion
                    and bool(exclude_ids or exclude_names_low)
                )
            }

        stop_words = {
            "a", "an", "the", "in", "on", "at", "for", "to",
            "of", "and", "or", "is", "are", "was", "were",
            "can", "i", "get", "my", "me", "we", "you", "he",
            "she", "it", "they", "this", "that", "what",
            "which", "how", "who", "where", "when", "why",
            "buying", "buy", "vacation", "tell", "about",
            "give", "please", "available", "scheme", "schemes",
            "government", "else", "other", "another", "apart",
            "from", "more"
        }

        if self.model is None:
            query_words = set(self._fallback_tokens(clean_query)) - stop_words
        else:
            query_words = {
                w.strip(".,!?:;()\"'")
                for w in clean_query.split()
            } - stop_words

        q_low = clean_query.lower()

        user_occ = (
            user_profile.get("occupation") or ""
        ).lower()

        user_state = user_profile.get("state")

        scored_chunks = []

        for chunk, scheme in filtered_results:

            chunk_vec = chunk.embedding

            if self.model is not None:

                # Full SentenceTransformer mode.
                # Recalculate missing or incompatible embeddings.
                if (
                    not isinstance(chunk_vec, list)
                    or len(chunk_vec) != len(query_vec)
                ):

                    chunk_vec = self.compute_embedding(
                        chunk.content
                    )

                    chunk.embedding = chunk_vec

                    try:
                        db.commit()
                    except Exception:
                        db.rollback()

            else:

                # Lightweight Render mode.
                # Never overwrite stored SentenceTransformer embeddings.
                chunk_vec = self.compute_embedding(
                    chunk.content
                )

            sim = self.cosine_similarity(
                query_vec,
                chunk_vec
            )

            # Keyword overlap across chunk and scheme fields.
            searchable_text = (
                f"{scheme.name} "
                f"{scheme.category} "
                f"{scheme.target_beneficiaries or ''} "
                f"{chunk.content}"
            ).lower()

            if self.model is None:
                chunk_words = set(self._fallback_tokens(searchable_text)) - stop_words
            else:
                chunk_words = {
                    w.strip(".,!?:;()\"'")
                    for w in searchable_text.split()
                } - stop_words

            common = query_words.intersection(chunk_words)

            keyword_boost = min(
                0.28,
                len(common) * 0.06
            )

            # Explicit scheme name and acronym matching.
            scheme_name_low = scheme.name.lower()

            name_boost = 0.0

            aliases = [
                scheme_name_low,
                "pm-kisan",
                "pmkisan",
                "pmfby",
                "fasal bima",
                "vidya lakshmi",
                "gruha lakshmi",
                "ayushman",
                "pm-jay",
                "post-matric",
                "scholarship"
            ]

            for alias in aliases:

                if (
                    alias in q_low
                    and alias.replace("-", "")
                    in scheme_name_low.replace("-", "")
                ):
                    name_boost = 0.25
                    break

            # Category and occupation relevance boost.
            cat_boost = 0.0

            if (
                "student" in q_low
                or "scholarship" in q_low
                or "education" in q_low
                or "loan" in q_low
                or user_occ == "student"
            ):

                if scheme.category == "Education":

                    cat_boost = 0.16

                    if (
                        "scholarship" in q_low
                        and "scholarship" in scheme_name_low
                    ):
                        cat_boost += 0.10

                    if (
                        "loan" in q_low
                        and "loan" in scheme_name_low
                    ):
                        cat_boost += 0.10

            if (
                "farmer" in q_low
                or "agriculture" in q_low
                or "kisan" in q_low
                or "crop" in q_low
                or "insurance" in q_low
                or user_occ == "farmer"
            ):

                if scheme.category == "Agriculture":

                    cat_boost = 0.16

                    if (
                        (
                            "insurance" in q_low
                            or "crop" in q_low
                            or "fasal" in q_low
                        )
                        and "fasal" in scheme_name_low
                    ):
                        cat_boost += 0.12

            if (
                "women" in q_low
                or "woman" in q_low
                or "female" in q_low
                or "gruha" in q_low
            ):

                if scheme.category == "Women Welfare":
                    cat_boost = 0.16

            if (
                "health" in q_low
                or "hospital" in q_low
                or "ayushman" in q_low
                or "medical" in q_low
            ):

                if scheme.category == "Health":
                    cat_boost = 0.16

            # State metadata adjustment.
            state_adj = self._is_state_compatible(
                scheme,
                user_state
            )

            # Section preference boost.
            sec_boost = (
                0.05
                if (
                    preferred_section
                    and chunk.section.lower()
                    == preferred_section.lower()
                )
                else 0.0
            )

            final_score = max(
                0.0,
                min(
                    1.0,
                    sim
                    + keyword_boost
                    + name_boost
                    + cat_boost
                    + state_adj
                    + sec_boost
                )
            )

            scored_chunks.append({
                "chunk_id": chunk.id,
                "scheme_id": scheme.id,
                "scheme_name": scheme.name,
                "department": scheme.department,
                "category": scheme.category,
                "description": scheme.description,
                "target_beneficiaries": scheme.target_beneficiaries,
                "benefits": scheme.benefits,
                "eligibility": scheme.eligibility,
                "application_steps": scheme.application_steps,
                "application_mode": scheme.application_mode,
                "application_location": scheme.application_location,
                "section": chunk.section,
                "content": chunk.content,
                "source_url": chunk.source_url,
                "source_domain": scheme.source_domain,
                "verification_status": chunk.verification_status,
                "source_published_at": scheme.source_published_at,
                "date_provenance": (
                    scheme.date_provenance or "seed_snapshot"
                ),
                "last_fetched_at": (
                    scheme.last_fetched_at.strftime("%Y-%m-%d")
                    if scheme.last_fetched_at
                    else "N/A"
                ),
                "last_verified_at": (
                    scheme.last_verified_at.strftime("%Y-%m-%d")
                    if scheme.last_verified_at
                    else "N/A"
                ),
                "eligibility_rules": scheme.eligibility_rules,
                "documents": scheme.documents,
                "similarity": final_score
            })

        scored_chunks.sort(
            key=lambda x: x["similarity"],
            reverse=True
        )

        top_similarity = (
            scored_chunks[0]["similarity"]
            if scored_chunks
            else 0.0
        )

        is_sufficient = top_similarity >= threshold

        if not is_sufficient:
            return {
                "is_sufficient": False,
                "chunks": [],
                "top_similarity": round(top_similarity, 3),
                "schemes_matched": [],
                "all_excluded": False
            }

        # Group chunks by scheme ID.
        by_scheme: Dict[int, List[Dict[str, Any]]] = {}

        for ch in scored_chunks:

            if ch["similarity"] < max(0.28, threshold - 0.15):
                continue

            sid = ch["scheme_id"]

            by_scheme.setdefault(
                sid,
                []
            ).append(ch)

        # Rank distinct schemes.
        ranked_scheme_groups = sorted(
            by_scheme.values(),
            key=lambda ch_list: ch_list[0]["similarity"],
            reverse=True
        )[:max_schemes]

        diversified_chunks = []
        schemes_matched = []

        for ch_list in ranked_scheme_groups:

            selected = ch_list[:chunks_per_scheme]

            diversified_chunks.extend(selected)

            first = selected[0]

            schemes_matched.append({
                "scheme_id": first["scheme_id"],
                "scheme_name": first["scheme_name"],
                "department": first["department"],
                "category": first["category"],
                "description": first["description"],
                "benefits": first["benefits"],
                "eligibility": first["eligibility"],
                "eligibility_rules": first["eligibility_rules"],
                "documents": first["documents"],
                "application_steps": first["application_steps"],
                "source_url": first["source_url"],
                "source_published_at": first["source_published_at"],
                "last_fetched_at": first["last_fetched_at"],
                "last_verified_at": first["last_verified_at"],
                "date_provenance": first["date_provenance"],
                "similarity": round(
                    first["similarity"],
                    3
                ),
            })

        limit = max(
            top_k,
            len(ranked_scheme_groups) * chunks_per_scheme
        )

        diversified_chunks = diversified_chunks[:limit]

        return {
            "is_sufficient": True,
            "chunks": diversified_chunks,
            "top_similarity": round(top_similarity, 3),
            "schemes_matched": schemes_matched,
            "all_excluded": False
        }


rag_pipeline = RAGPipeline()
