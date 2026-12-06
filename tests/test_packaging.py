from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from soundslikeme import REPO_URL, cli
from tests.helpers import TempHome

REPO = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO / "skills" / "soundslikeme"
SKILL_MD = SKILL_DIR / "SKILL.md"
POSTS_MD = SKILL_DIR / "modes" / "posts.md"
INSTALL_SH = REPO / "install.sh"
PLUGIN_JSON = REPO / ".claude-plugin" / "plugin.json"
MARKETPLACE_JSON = REPO / ".claude-plugin" / "marketplace.json"


def _frontmatter(text: str) -> dict:
    lines = text.split("\n")
    assert lines[0] == "---", "SKILL.md must start with frontmatter"
    end = lines.index("---", 1)
    fields = {}
    for line in lines[1:end]:
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields


class TestSkillMd(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SKILL_MD.read_text(encoding="utf-8")

    def test_frontmatter_has_name_and_description(self) -> None:
        fields = _frontmatter(self.text)
        self.assertEqual(fields.get("name"), "soundslikeme")
        self.assertTrue(fields.get("description"))

    def test_description_triggers_on_writing_requests(self) -> None:
        description = _frontmatter(self.text)["description"].lower()
        for phrase in ("linkedin", "in my voice", "sound like me", "less ai", "/soundslikeme"):
            self.assertIn(phrase, description)

    def test_every_cli_command_named_exists(self) -> None:
        # Commands are written as the first word of a code span: `setup --yes`, `posts confirm 1`.
        spans = re.findall(r"`([^`]+)`", self.text)
        named = {span.split()[0] for span in spans if re.fullmatch(r"[a-z]+", span.split()[0])}
        named -= {"npx", "opener", "middle", "last"}  # install tool and humour positions, not commands
        self.assertTrue(named, "SKILL.md should name CLI commands in code spans")
        unknown = named - set(cli.COMMANDS)
        self.assertEqual(unknown, set())

    def test_all_flows_reference_their_commands(self) -> None:
        for command in ("setup", "samples", "posts", "stats", "humor", "draft", "check",
                        "correct", "rules", "learn", "posted", "show", "card", "quiz", "export"):
            self.assertRegex(self.text, r"\b%s\b" % command)

    def test_uses_json_check_and_markers(self) -> None:
        self.assertIn("check", self.text)
        self.assertIn("--json", self.text)
        self.assertIn("<!-- soundslikeme:learned-rules:start -->", self.text)
        self.assertIn("<!-- soundslikeme:learned-rules:end -->", self.text)

    def test_humor_and_quiz_use_only_confirmed_posts(self) -> None:
        # humor and quiz need confirmed IDs; writing/posts.jsonl also holds pending and rejected rows.
        self.assertEqual(self.text.count("posts list --status confirmed"), 2)
        self.assertIn("Never use pending or rejected posts", self.text)

    def test_privacy_line_is_verbatim(self) -> None:
        self.assertIn("soundslikeme never uploads anything. It only downloads public posts you point it to, "
                      "and shows your AI agent a small, redacted sample of text you already sent it.",
                      self.text)

    def test_install_commands_name_the_real_owner(self) -> None:
        self.assertIn("npx skills add justhashim/soundslikeme", self.text)
        self.assertIn("/plugin marketplace add justhashim/soundslikeme", self.text)

    def test_stays_under_line_budget(self) -> None:
        self.assertLessEqual(len(self.text.split("\n")), 250)


class TestRepoOwner(unittest.TestCase):
    def test_repo_url_points_at_real_owner(self) -> None:
        self.assertEqual(REPO_URL, "https://github.com/justhashim/soundslikeme")

    def test_no_owner_placeholder_in_user_facing_files(self) -> None:
        files = [SKILL_MD, POSTS_MD, REPO / "README.md", PLUGIN_JSON, MARKETPLACE_JSON,
                 REPO / "skills" / "soundslikeme" / "scripts" / "soundslikeme" / "__init__.py"]
        for path in files:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("OWNER", text, path)
            self.assertNotIn("<owner>", text, path)


class TestCommunityFiles(unittest.TestCase):
    EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")

    def test_ci_workflow_matrix_and_command(self) -> None:
        text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn('python-version: ["3.9", "3.10", "3.11", "3.12", "3.13"]', text)
        self.assertIn("ubuntu-latest, macos-latest", text)
        self.assertIn("python -W error -m unittest discover -s tests -t .", text)
        self.assertIn("sh -n install.sh", text)
        self.assertIn("contents: read", text)

    def test_ci_uses_only_first_party_actions(self) -> None:
        text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        uses = re.findall(r"uses: (\S+)", text)
        self.assertTrue(uses)
        for action in uses:
            self.assertTrue(action.startswith("actions/"), action)

    def test_issue_chooser_blocks_blank_issues(self) -> None:
        text = (REPO / ".github" / "ISSUE_TEMPLATE" / "config.yml").read_text(encoding="utf-8")
        self.assertIn("blank_issues_enabled: false", text)

    def test_bug_report_asks_for_agent_and_privacy(self) -> None:
        text = (REPO / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml").read_text(encoding="utf-8")
        for needle in ("Claude Code", "Codex", "Gemini CLI", "Cursor",
                       "I removed any private text from this report."):
            self.assertIn(needle, text)

    MAINTAINER_EMAIL = "hashimmohammed212@gmail.com"

    def test_no_email_addresses_in_community_files(self) -> None:
        files = [REPO / "CONTRIBUTING.md", REPO / "SECURITY.md", REPO / "CODE_OF_CONDUCT.md",
                 REPO / "CHANGELOG.md", REPO / "README.md", *sorted((REPO / ".github").rglob("*"))]
        for path in files:
            if path.is_file():
                text = path.read_text(encoding="utf-8").replace(self.MAINTAINER_EMAIL, "")
                self.assertIsNone(self.EMAIL.search(text), path)

    def test_code_of_conduct_has_no_placeholder(self) -> None:
        text = (REPO / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")
        self.assertIn("Contributor Covenant", text)
        self.assertIn("version/2/1", text)
        self.assertNotIn("[INSERT", text)
        self.assertIn(self.MAINTAINER_EMAIL, text)
        self.assertNotIn("direct message", text)

    def test_security_policy_has_email_fallback(self) -> None:
        text = (REPO / "SECURITY.md").read_text(encoding="utf-8")
        self.assertIn(self.MAINTAINER_EMAIL, text)

    def test_changelog_has_v010_entry(self) -> None:
        text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## [0.1.0] - 2026-12-06", text)

    def test_readme_has_badges_and_contributing_links(self) -> None:
        text = (REPO / "README.md").read_text(encoding="utf-8")
        self.assertIn("https://github.com/justhashim/soundslikeme/actions/workflows/ci.yml/badge.svg", text)
        self.assertIn("(CONTRIBUTING.md)", text)
        self.assertIn("(SECURITY.md)", text)


class TestPostsMode(unittest.TestCase):
    def test_platform_notes_present(self) -> None:
        text = POSTS_MD.read_text(encoding="utf-8").lower()
        for needle in ("linkedin", "first line", "280", "thread", "blog", "title"):
            self.assertIn(needle, text)


class TestPluginManifests(unittest.TestCase):
    def test_plugin_json(self) -> None:
        data = json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "soundslikeme")
        self.assertEqual(data["version"], "0.1.0")
        self.assertEqual(data["repository"], REPO_URL)

    def test_marketplace_json(self) -> None:
        data = json.loads(MARKETPLACE_JSON.read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "soundslikeme")
        plugins = data["plugins"]
        self.assertEqual(len(plugins), 1)
        self.assertEqual(plugins[0]["name"], "soundslikeme")
        self.assertEqual(plugins[0]["version"], "0.1.0")


class TestInstallSh(TempHome):
    def setUp(self) -> None:
        super().setUp()
        self.fake_home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.fake_home, True)
        (self.fake_home / ".claude" / "skills").mkdir(parents=True)
        self.link = self.fake_home / ".claude" / "skills" / "soundslikeme"

    def _run(self, *args: str, cwd: Path) -> subprocess.CompletedProcess:
        env = dict(os.environ, HOME=str(self.fake_home))
        return subprocess.run(["sh", str(INSTALL_SH), *args], cwd=str(cwd), env=env,
                              capture_output=True, text=True)

    def test_is_executable(self) -> None:
        self.assertTrue(os.access(INSTALL_SH, os.X_OK))

    def test_links_into_present_agent_dir_from_any_cwd(self) -> None:
        result = self._run(cwd=self.fake_home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.link.is_symlink())
        self.assertEqual(os.path.realpath(self.link), str(SKILL_DIR.resolve()))
        self.assertIn(str(self.link), result.stdout)

    def test_skips_absent_agent_dirs(self) -> None:
        result = self._run(cwd=self.fake_home)
        self.assertFalse((self.fake_home / ".codex").exists())

    def test_never_overwrites_a_real_directory(self) -> None:
        self.link.mkdir()
        (self.link / "keep.txt").write_text("mine", encoding="utf-8")
        result = self._run(cwd=self.fake_home)
        self.assertFalse(self.link.is_symlink())
        self.assertEqual((self.link / "keep.txt").read_text(encoding="utf-8"), "mine")
        self.assertIn("not a symlink", result.stdout + result.stderr)

    def test_uninstall_removes_only_its_symlink(self) -> None:
        self._run(cwd=self.fake_home)
        self.assertTrue(self.link.is_symlink())
        result = self._run("--uninstall", cwd=self.fake_home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.link.exists() or self.link.is_symlink())
        self.assertTrue(SKILL_DIR.is_dir())

    def test_install_never_replaces_a_foreign_symlink(self) -> None:
        other = self.fake_home / "elsewhere"
        other.mkdir()
        self.link.symlink_to(other)
        result = self._run(cwd=self.fake_home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.link.is_symlink())
        self.assertEqual(os.readlink(self.link), str(other))
        self.assertIn(str(self.link), result.stderr)
        self.assertIn("remove it by hand", result.stderr)

    def test_install_twice_is_idempotent(self) -> None:
        first = self._run(cwd=self.fake_home)
        target_after_first = os.readlink(self.link)
        second = self._run(cwd=self.fake_home)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("already linked", second.stdout)
        self.assertEqual(os.readlink(self.link), target_after_first)
        self.assertEqual(os.path.realpath(self.link), str(SKILL_DIR.resolve()))
        self.assertIn("linked " + str(self.link), first.stdout)

    def test_uninstall_leaves_foreign_symlink_alone(self) -> None:
        other = self.fake_home / "elsewhere"
        other.mkdir()
        self.link.symlink_to(other)
        self._run("--uninstall", cwd=self.fake_home)
        self.assertTrue(self.link.is_symlink())
        self.assertEqual(os.readlink(self.link), str(other))


if __name__ == "__main__":
    unittest.main()
