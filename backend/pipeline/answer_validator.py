import re
from typing import List, Dict, Any, Tuple


class GroundednessValidator:
    """
    Anti-Hallucination Answer Validator.
    Verifies that key numbers, URLs, dates, and amounts in the LLM response
    exist in the retrieved government context.
    """

    REJECTION_MESSAGES = {
        "en": "I couldn't verify that information from the available government sources. Please refer directly to official government portals.",
        "kn": "ಲಭ್ಯವಿರುವ ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಮೂಲಗಳಿಂದ ಈ ಮಾಹಿತಿಯನ್ನು ಪರಿಶೀಲಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್‌ಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.",
        "hi": "उपलब्ध सरकारी स्रोतों से इस जानकारी की पुष्टि नहीं की जा सकी। कृपया सीधे आधिकारिक सरकारी पोर्टल देखें।",
        "ta": "கிடைக்கக்கூடிய அரசு ஆதாரங்களில் இருந்து இந்தத் தகவலை உறுதிப்படுத்த முடியவில்லை. தயவுசெய்து அதிகாரப்பூர்வ அரசு இணையதளங்களைப் பார்க்கவும்."
    }

    TRUSTED_URL_FRAGMENTS = (
        "pmkisan", "pmfby", "nha.gov.in", "pmjay", "vidyalakshmi",
        "scholarships", "sevasindhugs", "ssp.postmatric", "myscheme.gov.in",
        "gov.in", "nic.in"
    )

    def validate(
        self,
        llm_response: str,
        retrieved_context: List[Dict[str, Any]],
        target_language: str = "en"
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Validates LLM response against context.
        Returns:
            is_valid (bool): True if answer passes grounding checks.
            validated_response (str): Original answer or localized abstention message.
            validation_meta (dict): Details of check results.
        """
        lang = target_language if target_language in self.REJECTION_MESSAGES else "en"
        if not llm_response or not retrieved_context:
            return False, self.REJECTION_MESSAGES[lang], {"reason": "Empty response or context"}

        # Combine all retrieved text including full scheme fields
        context_parts = []
        for c in retrieved_context:
            context_parts.extend([
                str(c.get("content", "")),
                str(c.get("description", "")),
                str(c.get("benefits", "")),
                str(c.get("eligibility", "")),
                str(c.get("application_steps", "")),
                str(c.get("source_url", "")),
            ])
        context_text = " ".join(context_parts).lower()
        context_digits_only = re.sub(r'[,\s]', '', context_text)

        # Extract monetary amounts / percentages from response
        response_amounts = re.findall(
            r'(?:₹|rs\.?|inr|\$)\s?\d+(?:,\d+)*(?:\.\d+)?|\b\d+(?:\.\d+)?%',
            llm_response,
            re.IGNORECASE
        )

        unsupported_amounts = []
        for amt in response_amounts:
            num_clean = re.sub(r'[^\d.]', '', amt)
            if num_clean and float(num_clean) > 0:
                if (
                    num_clean not in context_text
                    and num_clean.replace(".", "") not in context_digits_only
                    and amt.lower() not in context_text
                ):
                    unsupported_amounts.append(amt)

        # Extract URLs from response
        response_urls = re.findall(r'https?://[^\s)]+', llm_response)
        unsupported_urls = []
        context_urls = [c.get("source_url", "").lower() for c in retrieved_context]

        for url in response_urls:
            url_clean = url.rstrip('.,;').lower()
            if not any(url_clean in cu for cu in context_urls) and not any(frag in url_clean for frag in self.TRUSTED_URL_FRAGMENTS):
                unsupported_urls.append(url)

        is_valid = len(unsupported_amounts) == 0 and len(unsupported_urls) == 0

        validation_meta = {
            "unsupported_amounts": unsupported_amounts,
            "unsupported_urls": unsupported_urls,
            "is_grounded": is_valid
        }

        if not is_valid:
            print(f"[AnswerValidator] Rejected unverified LLM output! Meta: {validation_meta}")
            return False, self.REJECTION_MESSAGES[lang], validation_meta

        return True, llm_response, validation_meta


answer_validator = GroundednessValidator()
