# Zig skills

Source-controlled Codex guidance for writing and reviewing Zig. `zig-code-review` includes reusable review patterns and generic synthetic examples. `zig-project-layout` is maintained separately.

## Install or update

Clone this repository to `~/code/zig-skill-ai`. To replace an existing local installation without losing it:

```sh
mkdir -p "$HOME/.codex/skills" "$HOME/.codex/skill-backups"
backup=$(mktemp -d "$HOME/.codex/skill-backups/zig-code-review.XXXXXX")
if [ -e "$HOME/.codex/skills/zig-code-review" ] || [ -L "$HOME/.codex/skills/zig-code-review" ]; then
  mv "$HOME/.codex/skills/zig-code-review" "$backup/zig-code-review"
fi
ln -s "$HOME/code/zig-skill-ai/zig-code-review" "$HOME/.codex/skills/zig-code-review"
```

Start a new Codex session to refresh skill discovery. Edit the checkout and commit changes there; the installed symlink reads the same files. Update the checkout with `git pull --ff-only` when it has no uncommitted changes.

Run `python3 -m unittest discover -s tests -v` to validate the skill metadata, local references, and the clone/backup/symlink installation flow. Behavioral review of skill guidance is separate from these structural checks.
