from __future__ import annotations

import unittest

from soundslikeme.filters import clean
from soundslikeme.redact import redact


class TestRedact(unittest.TestCase):
    def test_secret_mid_sentence_is_redacted_and_message_kept(self):  # Review Focus 2
        t, counts = redact("ok so my key is sk-ant-api03-AbC123xyz789def456ghi and it still fails lol")
        self.assertIn("[REDACTED:key]", t)
        self.assertNotIn("sk-ant", t)
        self.assertEqual(counts, {"key": 1})
        self.assertEqual(clean(t)[1], "ok")

    def test_known_prefix_keys(self):
        for secret in ["ghp_abcdefghijklmnop1234", "github_pat_11ABCDEFG0123456789", "xoxb-1234567890-abcdefghij", "AKIAIOSFODNN7EXAMPLE"]:
            t, counts = redact(f"token {secret} here")
            self.assertEqual(t, "token [REDACTED:key] here", secret)
            self.assertEqual(counts, {"key": 1}, secret)

    def test_long_mixed_token_is_key(self):
        t, counts = redact("value aB3dE5gH7jK9mN1pQ3rS5tU7vW9xY1zA3 here")
        self.assertEqual(t, "value [REDACTED:key] here")
        self.assertEqual(counts, {"key": 1})

    def test_long_word_without_digits_is_not_key(self):
        t, counts = redact("supercalifragilisticexpialidocious_is_a_long_word_ok")
        self.assertEqual(t, "supercalifragilisticexpialidocious_is_a_long_word_ok")
        self.assertEqual(counts, {})

    def test_email(self):
        t, counts = redact("mail me at jane.doe@example.com please")
        self.assertEqual(t, "mail me at [REDACTED:email] please")
        self.assertEqual(counts, {"email": 1})

    def test_phone(self):
        t, counts = redact("call +91 98765 43210 now")
        self.assertEqual(t, "call [REDACTED:phone] now")
        self.assertEqual(counts, {"phone": 1})
        t, counts = redact("or 987-654-3210 ok")
        self.assertEqual(t, "or [REDACTED:phone] ok")
        self.assertEqual(counts, {"phone": 1})

    def test_jwt(self):
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.dGVzdHNpZ25hdHVyZQ"
        t, counts = redact(f"header is {jwt} ok")
        self.assertEqual(t, "header is [REDACTED:jwt] ok")
        self.assertEqual(counts, {"jwt": 1})

    def test_pem_private_key(self):
        pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIBOgIBAAJBAKj\n-----END RSA PRIVATE KEY-----"
        t, counts = redact(f"here it is:\n{pem}\nthanks")
        self.assertEqual(t, "here it is:\n[REDACTED:private_key]\nthanks")
        self.assertEqual(counts, {"private_key": 1})

    def test_plain_url_kept_token_url_redacted(self):
        t, counts = redact(
            "see https://example.com/docs?page=2 and https://api.example.com/x?access_token=abc123 now"
        )
        self.assertEqual(t, "see https://example.com/docs?page=2 and [REDACTED:url] now")
        self.assertEqual(counts, {"url": 1})

    def test_plain_text_untouched(self):
        t, counts = redact("nothing to see here at all")
        self.assertEqual(t, "nothing to see here at all")
        self.assertEqual(counts, {})


if __name__ == "__main__":
    unittest.main()
