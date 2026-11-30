import re

class PIIScrubber:
    """
    Detects and scrubs Personally Identifiable Information (PII)
    such as phone numbers, 12-digit Aadhaar-like numbers, email addresses,
    and bank account numbers to protect citizen privacy.
    """

    def __init__(self):
        # 10-digit Indian Mobile Numbers (starting 6-9)
        self.phone_pattern = re.compile(r'\b[6-9]\d{9}\b')
        # 12-digit Aadhaar pattern (4-4-4 or 12 continuous digits)
        self.aadhaar_pattern = re.compile(r'(?<!\d[ -])\b\d{4}[-\s]?\d{4}[-\s]?\d{4}\b(?![-\s]?\d)')
        # Email pattern
        self.email_pattern = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
        # Bank account numbers (9 to 18 digits, optionally separated by spaces or hyphens)
        self.bank_acc_pattern = re.compile(r'\b\d(?:[ -]*\d){8,17}\b')

    def scrub(self, text: str) -> tuple[str, dict]:
        """
        Scrubs PII from input text.
        Returns:
            clean_text (str): Text with sensitive details replaced by placeholders.
            detected_pii (dict): Summary of scrubbed item counts.
        """
        if not text:
            return "", {}

        detected = {
            "phone_numbers": 0,
            "aadhaar_numbers": 0,
            "emails": 0,
            "bank_accounts": 0
        }

        # Scrub Aadhaar first (to avoid phone pattern collision)
        def aadhaar_repl(match):
            detected["aadhaar_numbers"] += 1
            return "[AADHAAR_REDACTED]"

        scrubbed = self.aadhaar_pattern.sub(aadhaar_repl, text)

        # Scrub Email
        def email_repl(match):
            detected["emails"] += 1
            return "[EMAIL_REDACTED]"

        scrubbed = self.email_pattern.sub(email_repl, scrubbed)

        # Scrub Phone
        def phone_repl(match):
            detected["phone_numbers"] += 1
            return "[PHONE_REDACTED]"

        scrubbed = self.phone_pattern.sub(phone_repl, scrubbed)

        def bank_account_repl(match):
            detected["bank_accounts"] += 1
            return "[BANK_ACCOUNT_REDACTED]"

        scrubbed = self.bank_acc_pattern.sub(bank_account_repl, scrubbed)

        return scrubbed, detected

pii_scrubber = PIIScrubber()
