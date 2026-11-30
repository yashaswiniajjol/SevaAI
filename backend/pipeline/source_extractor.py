import hashlib
import re
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from typing import Dict, Any, Tuple, Optional
from config import settings

class OfficialSourceExtractor:
    """
    Ingest, fetch, clean, and structure scheme information
    from allowed official government website URLs (.gov.in, etc.).
    """

    def is_domain_allowed(self, url: str) -> bool:
        """
        Verifies if the domain belongs to allowed official government TLDs/domains.
        Strict verification: Only official government domains (.gov.in, .nic.in, .gov)
        or explicitly whitelisted government portals are permitted.
        Arbitrary .org.in or .edu.in domains are NOT treated as government sources automatically.
        Rejects internal addresses, private IPs, and non-HTTP protocols (SSRF protection).
        """
        try:
            parsed = urlparse(url)
            if parsed.scheme not in ["http", "https"]:
                return False

            domain = (parsed.hostname or "").lower()
            if not domain:
                return False

            # SSRF Protection: Reject localhost, loopback, private and cloud metadata IPs
            if domain in ["localhost", "127.0.0.1", "::1", "0.0.0.0", "169.254.169.254"]:
                return False
            if domain.startswith("10.") or domain.startswith("192.168."):
                return False
            if re.match(r"^172\.(1[6-9]|2[0-9]|3[0-1])\.", domain):
                return False

            # Strict official government TLDs
            official_gov_tlds = [".gov.in", ".nic.in", ".gov"]
            for tld in official_gov_tlds:
                if domain.endswith(tld) or domain == tld.lstrip("."):
                    return True

            # Explicitly whitelisted official portals
            clean_allowed = [d.strip().lower() for d in settings.ALLOWED_DOMAINS if d.strip()]
            for allowed_dom in clean_allowed:
                if domain == allowed_dom or domain.endswith("." + allowed_dom):
                    return True

            return False
        except Exception as e:
            print(f"[SourceExtractor] Domain validation failed ({type(e).__name__})")
            return False

    def categorize_content(self, text: str, title: str) -> str:
        """Infers the most appropriate civic category from text and title."""
        combined = f"{title} {text}".lower()
        if any(w in combined for w in ["kisan", "farmer", "agriculture", "crop", "fasal", "krishi", "landholding"]):
            return "Agriculture"
        elif any(w in combined for w in ["student", "scholarship", "education", "college", "school", "tuition", "degree", "loan"]):
            return "Education"
        elif any(w in combined for w in ["woman", "women", "female", "girl", "mother", "maternity", "mahila", "gruha"]):
            return "Women Welfare"
        elif any(w in combined for w in ["health", "hospital", "medical", "treatment", "ayushman", "arogya", "swasthya"]):
            return "Health"
        elif any(w in combined for w in ["pension", "elderly", "disabled", "disability", "social security", "welfare"]):
            return "Social Safety"
        return "General Welfare"

    async def fetch_and_extract(self, url: str) -> Tuple[bool, Dict[str, Any], str]:
        """
        Fetches web page, removes boilerplate HTML noise,
        extracts text and attempts structured scheme extraction.
        Returns:
            success (bool), extracted_data (dict), message_or_reason (str)
        """
        if not self.is_domain_allowed(url):
            return False, {}, f"Domain '{urlparse(url).netloc}' is not in the official government allowed domain list."

        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SevaAI Civic Services Copilot/1.0"
            }
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                res = await client.get(url, headers=headers)

            if not self.is_domain_allowed(str(res.url)):
                return False, {}, f"Security check: Redirected to disallowed domain '{urlparse(str(res.url)).netloc}'."

            if res.status_code != 200:
                return False, {}, f"HTTP {res.status_code} error fetching official page."

            html_content = res.text
            soup = BeautifulSoup(html_content, "html.parser")

            # Extract genuine source publication/last-modified date if available (never invent dates)
            source_published_at = None
            last_mod_hdr = res.headers.get("last-modified") or res.headers.get("Last-Modified")
            if last_mod_hdr:
                source_published_at = last_mod_hdr.strip()
            else:
                for meta_attr, meta_val in [
                    ("property", "article:modified_time"),
                    ("property", "article:published_time"),
                    ("name", "last-modified"),
                    ("name", "pubdate"),
                    ("name", "DC.date.modified"),
                    ("name", "DC.date.issued")
                ]:
                    meta_tag = soup.find("meta", attrs={meta_attr: meta_val})
                    if meta_tag and meta_tag.get("content"):
                        source_published_at = meta_tag["content"].strip()[:100]
                        break

            # Remove noise scripts, styles, navs, footers, headers
            for element in soup(["script", "style", "nav", "footer", "header", "aside", "form"]):
                element.decompose()

            h1 = soup.find("h1")
            if h1 and h1.text.strip():
                title = h1.text.strip()
            elif soup.title and soup.title.string and soup.title.string.strip():
                title = soup.title.string.strip()
            else:
                title = "Unknown"

            main_content = soup.get_text(separator="\n")
            lines = [line.strip() for line in main_content.splitlines() if line.strip()]
            clean_text = "\n".join(lines[:300]) # First 300 lines

            # Compute content hash for refresh detection
            content_hash = hashlib.sha256(clean_text.encode("utf-8")).hexdigest() if clean_text else "Unknown"

            eligibility_snippet = "Unknown"
            benefits_snippet = "Unknown"
            docs_snippet = []
            steps_snippet = "Unknown"
            department_snippet = "Unknown"
            category_snippet = self.categorize_content(clean_text, title)
            application_mode_snippet = "Unknown"

            for line in lines:
                l_lower = line.lower()
                if eligibility_snippet == "Unknown" and "eligib" in l_lower and len(line) > 15:
                    eligibility_snippet = line
                elif benefits_snippet == "Unknown" and ("benefit" in l_lower or "assistance" in l_lower or "incentive" in l_lower) and len(line) > 15:
                    benefits_snippet = line
                elif ("document" in l_lower or "doc" in l_lower) and len(line) > 10:
                    if line[:100] not in docs_snippet:
                        docs_snippet.append(line[:100])
                elif steps_snippet == "Unknown" and ("apply" in l_lower or "step" in l_lower or "procedure" in l_lower or "how to" in l_lower) and len(line) > 15:
                    steps_snippet = line
                elif department_snippet == "Unknown" and ("ministry" in l_lower or "department" in l_lower or "govt" in l_lower) and len(line) > 10:
                    department_snippet = line[:150]

            description_val = (clean_text[:400] + "...") if clean_text and clean_text != "Unknown" else "Unknown"

            extracted_data = {
                "url": url,
                "domain": urlparse(url).netloc,
                "title": title[:200],
                "clean_text": clean_text[:3000] if clean_text else "Unknown",
                "content_hash": content_hash,
                "source_published_at": source_published_at,
                "scheme_fields": {
                    "name": title[:200],
                    "department": department_snippet,
                    "category": category_snippet,
                    "description": description_val,
                    "eligibility": eligibility_snippet,
                    "benefits": benefits_snippet,
                    "documents": docs_snippet[:5],
                    "application_steps": steps_snippet,
                    "application_mode": application_mode_snippet,
                    "official_source_url": url,
                    "source_domain": urlparse(url).netloc
                }
            }

            return True, extracted_data, "Successfully fetched and extracted readable scheme data from official source."

        except Exception as e:
            print(f"[SourceExtractor] Ingestion failed ({type(e).__name__})")
            return False, {}, "Source extraction failed. Verify the official source URL and try again."

source_extractor = OfficialSourceExtractor()
