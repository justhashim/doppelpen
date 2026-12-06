from __future__ import annotations

import unittest

from soundslikeme.filters import clean, is_english


class TestClean(unittest.TestCase):
    def test_clean_reasons(self):
        cases = {
            "yes": "short",
            "/compact": "command",
            "<command-name>/model</command-name>": "command",
            "```py\nprint(1)\nprint(2)\nprint(3)\n```\nfix": "code",
            "enthaa ith sheriyaavunnilla machane": "non_english",
            "idk why but the build keeps failing on my machine": "ok",
        }
        for text, reason in cases.items():
            self.assertEqual(clean(text)[1], reason, text)

    def test_clean_strips_system_reminder_keeps_user_text(self):
        text, reason = clean(
            "<system-reminder>Hooks say stuff here</system-reminder>\n"
            "Why does this build keep failing on my machine?"
        )
        self.assertEqual(reason, "ok")
        self.assertEqual(text, "Why does this build keep failing on my machine?")

    def test_pasted_content_block_removed(self):
        text, reason = clean(
            '<pasted_content id="1">a long wall of pasted log output here</pasted_content>\n'
            "why is this so slow on my laptop after the update, I already restarted it twice and nothing changed"
        )
        self.assertEqual(reason, "ok")
        self.assertEqual(
            text,
            "why is this so slow on my laptop after the update, I already restarted it twice and nothing changed",
        )

    def test_stack_trace_lines_removed(self):
        text, reason = clean(
            'Traceback (most recent call last):\n  File "/x/y.py", line 3\n'
            "ValueError happened when I ran the script again today"
        )
        self.assertEqual(reason, "ok")
        self.assertEqual(text, "ValueError happened when I ran the script again today")

    def test_file_paths_removed(self):
        text, reason = clean("can you check /home/me/proj/src/app.py for the bug please")
        self.assertEqual(reason, "ok")
        self.assertEqual(text, "can you check for the bug please")

    def test_rejected_text_returns_none(self):
        self.assertIsNone(clean("/compact")[0])
        self.assertIsNone(clean("yes")[0])

    def test_interrupted_marker_is_command(self):
        self.assertEqual(clean("[Request interrupted by user] stop")[1], "command")


class TestIsEnglish(unittest.TestCase):
    def test_english_sentence(self):
        self.assertTrue(is_english("the quick brown fox is on the mat"))

    def test_needs_four_words(self):
        self.assertFalse(is_english("the and of"))

    def test_no_stopwords_is_not_english(self):
        self.assertFalse(is_english("enthaa ith sheriyaavunnilla machane"))



class BashBlockTests(unittest.TestCase):
    def test_bash_only_message_is_dropped(self):
        for tag in ("bash-input", "bash-stdout", "bash-stderr"):
            text = "<%s>ls -la the whole folder and then show me every file here</%s>" % (tag, tag)
            cleaned, reason = clean(text)
            self.assertIsNone(cleaned, tag)
            self.assertIn(reason, ("short", "command", "code"), tag)
        both = ("<bash-input>git status please show me what changed today</bash-input>"
                "<bash-stdout>nothing to commit and the working tree is clean right now</bash-stdout>"
                "<bash-stderr></bash-stderr>")
        self.assertIsNone(clean(both)[0])

    def test_prose_plus_bash_block_keeps_prose(self):
        text = ("<bash-input>echo hello there my friend</bash-input>\n"
                "<bash-stdout>hello there my friend</bash-stdout>\n"
                "honestly i have no idea why this keeps failing on my machine")
        cleaned, reason = clean(text)
        self.assertEqual(reason, "ok")
        self.assertEqual(cleaned, "honestly i have no idea why this keeps failing on my machine")


if __name__ == "__main__":
    unittest.main()


class TestPasteRatio(unittest.TestCase):
    def test_system_reminder_does_not_count_toward_paste_ratio(self):
        msg = "why does this build keep failing on my machine after the update today"
        text, reason = clean("<system-reminder>" + "x" * 3000 + "</system-reminder>\n" + msg)
        self.assertEqual(reason, "ok")
        self.assertEqual(text, msg)


class TestPastedBlocks(unittest.TestCase):
    TAIL = "why is this so slow on my laptop after the update, I already restarted it twice"

    def test_id_attributed_open_and_close_removed(self):
        text, reason = clean(
            '<pasted_content id="2a5f">job post line one\nline two of the paste</pasted_content id="2a5f">\n'
            + self.TAIL)
        self.assertEqual(reason, "ok")
        self.assertEqual(text, self.TAIL)

    def test_plain_tags_removed(self):
        text, reason = clean(
            "<pasted_content>some pasted log text</pasted_content>\n" + self.TAIL)
        self.assertEqual(reason, "ok")
        self.assertEqual(text, self.TAIL)

    def test_ellipsis_in_open_tag_removed(self):
        text, reason = clean(
            '<pasted_content id="9f\u2026">pasted text here</pasted_content id="9f">\n' + self.TAIL)
        self.assertEqual(reason, "ok")
        self.assertEqual(text, self.TAIL)

    def test_unclosed_open_runs_to_end(self):
        text, reason = clean(self.TAIL + '\n<pasted_content id="1">pasted job post, never closed\nmore paste')
        self.assertEqual(reason, "ok")
        self.assertEqual(text, self.TAIL)

    def test_text_before_and_after_paste_is_kept(self):
        text, reason = clean(
            "before the paste I was saying something useful\n"
            '<pasted_content id="1">pasted middle block with many words</pasted_content id="1">\n'
            "and after the paste I still have a point to make")
        self.assertEqual(reason, "ok")
        self.assertEqual(text, "before the paste I was saying something useful\n"
                               "and after the paste I still have a point to make")

    def test_mostly_paste_message_is_pasted(self):
        paste = "lorem ipsum dolor sit amet " * 40
        text, reason = clean(
            '<pasted_content id="7">' + paste + '</pasted_content id="7">\nok')
        self.assertIsNone(text)
        self.assertEqual(reason, "pasted")


class TestHarnessBlocks(unittest.TestCase):
    TAIL = "why does the deploy keep timing out on the staging box after the update today"

    def test_task_notification_stripped_and_not_counted_in_ratio(self):
        text, reason = clean(
            "<task-notification>" + "background task output " * 200 + "</task-notification>\n" + self.TAIL)
        self.assertEqual(reason, "ok")
        self.assertEqual(text, self.TAIL)

    def test_message_that_is_only_task_notification_is_short(self):
        self.assertEqual(clean("<task-notification>done, exit 0</task-notification>")[1], "short")

    def test_artifact_authored_by_others_is_command(self):
        text, reason = clean('<artifact-content-authored-by-others/>\n' + self.TAIL)
        self.assertIsNone(text)
        self.assertEqual(reason, "command")

    def test_artifact_marker_mid_text_is_not_a_skip_by_itself(self):
        text, reason = clean(self.TAIL + " and then <artifact-content-authored-by-others/> appeared")
        self.assertEqual(reason, "ok")


class TestTooLong(unittest.TestCase):
    def test_over_600_words_is_too_long(self):
        text, reason = clean(("the deploy keeps failing on staging and I am not sure why " * 80).strip())
        self.assertIsNone(text)
        self.assertEqual(reason, "too_long")

    def test_exactly_600_words_is_kept(self):
        msg = ("the deploy keeps failing on staging and I am not sure why " * 50).strip()
        from soundslikeme.text import words
        self.assertEqual(len(words(msg)), 600)
        self.assertEqual(clean(msg)[1], "ok")
