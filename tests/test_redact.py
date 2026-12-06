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



class FinalWaveRedactTests(unittest.TestCase):
    def test_connection_string_credentials(self):
        t, counts = redact("use postgres://u:hunter2@localhost/db for it")
        self.assertNotIn("hunter2", t)
        self.assertIn("localhost/db", t)
        self.assertIn("[REDACTED:", t)
        self.assertGreaterEqual(sum(counts.values()), 1)
        t, _ = redact("mongodb+srv://admin:p4ss@cluster0.example.net/x")
        self.assertNotIn("p4ss", t)

    def test_bearer_token(self):
        t, counts = redact("curl -H 'Authorization: Bearer abcdEFGH12345678ijkl' now")
        self.assertNotIn("abcdEFGH12345678ijkl", t)
        self.assertIn("[REDACTED:key]", t)
        short, _ = redact("the Bearer of bad news")
        self.assertEqual(short, "the Bearer of bad news")
        short, _ = redact("Bearer abc123")
        self.assertEqual(short, "Bearer abc123")

    def test_plain_url_kept(self):
        url = "https://example.com/u/jane/profile?id=5"
        self.assertEqual(redact("see " + url + " ok"), ("see " + url + " ok", {}))

    def test_plain_url_with_user_only_authority_kept(self):
        t, _ = redact("mailto-like https://example.com/a@b is fine")
        self.assertIn("https://example.com/a@b", t)

    def test_email_is_linear_time(self):
        import time
        for blob in ("x" * 300000, ("a." * 150000)):
            start = time.perf_counter()
            redact(blob)
            self.assertLess(time.perf_counter() - start, 1.0)

    def test_emails_still_redacted(self):
        for text, want in [("mail jane.doe+tag@example.co.uk now", "mail [REDACTED:email] now"),
                           ("a@b.io", "[REDACTED:email]"),
                           ("(x_y%z@sub.example.com)", "([REDACTED:email])")]:
            self.assertEqual(redact(text)[0], want, text)


if __name__ == "__main__":
    unittest.main()


class TestRedactGaps(unittest.TestCase):
    def test_pgp_private_key_block_redacted(self):
        pgp = "-----BEGIN PGP PRIVATE KEY BLOCK-----\nlQOYBF8abc\nxyz=\n-----END PGP PRIVATE KEY BLOCK-----"
        t, counts = redact(f"keys:\n{pgp}\nthanks")
        self.assertEqual(t, "keys:\n[REDACTED:private_key]\nthanks")
        self.assertEqual(counts, {"private_key": 1})

    def test_unterminated_pem_runs_to_blank_line(self):
        t, counts = redact(
            "here:\n-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA0Z3VS5\nab+/cd==\n\nthanks for reading"
        )
        self.assertEqual(t, "here:\n[REDACTED:private_key]\n\nthanks for reading")
        self.assertEqual(counts, {"private_key": 1})

    def test_unterminated_pem_at_end_of_text(self):
        t, counts = redact("-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkq\nshort")
        self.assertEqual(t, "[REDACTED:private_key]")
        self.assertEqual(counts, {"private_key": 1})

    def test_phone_shapes(self):
        for phone in ["(555) 123-4567", "+1 (555) 123-4567", "555.123.4567", "+91 98765 43210"]:
            t, counts = redact(f"call me on {phone} later")
            self.assertEqual(t, "call me on [REDACTED:phone] later", phone)
            self.assertEqual(counts, {"phone": 1}, phone)

    def test_token_in_fragment_redacted(self):
        for frag in ["#access_token=abc123xyz", "#id_token=eyy999"]:
            t, counts = redact(f"login https://app.example.com/cb{frag} kthx")
            self.assertEqual(t, "login [REDACTED:url] kthx", frag)
            self.assertEqual(counts, {"url": 1}, frag)

    def test_slack_webhook_redacted(self):
        t, counts = redact("hook https://hooks.slack.com/services/T000/B000/abcDEF123 ok")
        self.assertEqual(t, "hook [REDACTED:url] ok")
        self.assertEqual(counts, {"url": 1})

    def test_assignments_replace_only_value(self):
        cases = {
            "password: hunter2xyz": "password: [REDACTED:key]",
            "password=hunter2xyz": "password=[REDACTED:key]",
            "api_key = abcd1234efgh": "api_key = [REDACTED:key]",
            "secret: topsecretvalue": "secret: [REDACTED:key]",
            "token=zz99yy88xx77": "token=[REDACTED:key]",
            "API_KEY: abcd1234efgh": "API_KEY: [REDACTED:key]",
            '"token": "zz99yy88xx77"': '"token": "[REDACTED:key]"',
        }
        for text, expected in cases.items():
            t, counts = redact(text)
            self.assertEqual(t, expected, text)
            self.assertEqual(counts, {"key": 1}, text)

    def test_base64_40_chars_redacted(self):
        tok = "A1b2+" * 8  # 40 chars, letters, digits and "+"
        t, counts = redact(f"aws secret {tok} ok")
        self.assertEqual(t, "aws secret [REDACTED:key] ok")
        self.assertEqual(counts, {"key": 1})

    def test_jwt_with_empty_signature(self):
        t, counts = redact("tok eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0. ok")
        self.assertEqual(t, "tok [REDACTED:jwt] ok")
        self.assertEqual(counts, {"jwt": 1})

    def test_ordinary_text_not_redacted(self):
        for text in [
            "I shipped v2.5.1 yesterday",
            "the deadline is 2026-12-06 at noon",
            "only 1234 people came",
            "the password reset email never arrived",
            "token count: 3 today",
            "see https://example.com/docs for details",
            "meeting at 10:30 with the team",
        ]:
            t, counts = redact(text)
            self.assertEqual(t, text)
            self.assertEqual(counts, {}, text)
