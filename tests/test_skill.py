import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def validate(skill):
    text = (skill / "SKILL.md").read_text()
    header = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
    if header is None:
        raise ValueError("Missing frontmatter")
    # This skill uses only two plain scalar fields; reject changes needing a YAML parser.
    fields = dict(line.split(": ", 1) for line in header[1].splitlines())
    if set(fields) != {"name", "description"}:
        raise ValueError("Expected name and description")
    if fields["name"] != skill.name or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", fields["name"]):
        raise ValueError("Invalid skill name")
    if len(fields["name"]) > 64 or not 0 < len(fields["description"]) <= 1024:
        raise ValueError("Invalid metadata length")
    for document in skill.rglob("*.md"):
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", document.read_text()):
            if "://" not in target and not target.startswith("#"):
                if not (document.parent / target.split("#", 1)[0]).is_file():
                    raise ValueError(f"Broken reference: {target}")


class SkillTests(unittest.TestCase):
    def test_metadata_and_references(self):
        validate(ROOT / "zig-code-review")

    def test_invalid_metadata_and_missing_reference_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            skill = Path(temporary) / "example"
            skill.mkdir()
            source = skill / "SKILL.md"
            source.write_text("---\nname: wrong\ndescription: Example\n---\n")
            with self.assertRaises(ValueError):
                validate(skill)
            source.write_text("---\nname: example\ndescription: Example\n---\n[Missing](references/missing.md)\n")
            with self.assertRaises(ValueError):
                validate(skill)

    def test_clone_backup_and_symlink_installation(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            checkout = home / "code/zig-skill-ai"
            checkout.parent.mkdir()
            subprocess.run(["git", "clone", "--quiet", str(ROOT), str(checkout)], check=True)
            installed = home / ".codex/skills/zig-code-review"
            installed.mkdir(parents=True)
            (installed / "original").write_text("preserve me")
            readme = (checkout / "README.md").read_text()
            installation = readme.split("```sh\n", 1)[1].split("```", 1)[0]
            subprocess.run(["sh", "-eu", "-c", installation], env={**os.environ, "HOME": str(home)}, check=True)
            self.assertTrue(installed.is_symlink())
            self.assertEqual(installed.resolve(), (checkout / "zig-code-review").resolve())
            validate(installed)
            backups = list((home / ".codex/skill-backups").glob("*/zig-code-review/original"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(), "preserve me")

    def test_error_cleanup_guidance_shows_both_exit_orders(self):
        skill = ROOT / "zig-code-review"
        self.assertIn("`errdefer`", (skill / "SKILL.md").read_text())
        text = (skill / "references/findings.md").read_text()
        section = text.split("### Error reporting after cleanup", 1)[1].split("\n### ", 1)[0]
        self.assertIn("reverse registration order", section)
        examples = re.findall(r"```zig\n(.*?)```", section, re.S)
        self.assertEqual(len(examples), 2)
        for example, expected in zip(examples, (["close", "markFailed"], ["markFailed", "close"])):
            calls = re.findall(r"^(?:err)?defer job\.(\w+)\(\);", example, re.M)
            self.assertEqual(calls[::-1], expected)
            self.assertTrue(example.rstrip().endswith("try job.run();"))
