"""List manual sentences that existed at a git ref and exist nowhere now.

Usage: python scripts/manual_sentences.py <ref>

Used while restructuring the manual: text that moves between pages still
matches, so what this prints is text that was dropped or reworded. Each
line needs a reason (a deliberate cut, or a duplicate kept elsewhere).
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FENCE = re.compile(r"^```.*?^```", re.M | re.S)
SPLIT = re.compile(r"(?<=[.?!])\s+")


def norm(s):
    s = re.sub(r"[`*]", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)  # keep link text only
    s = re.sub(r"^\s*(?:[-#>]+|\d+\.)\s*", "", s)    # list, heading, quote marks
    return re.sub(r"\s+", " ", s).strip()


def sentences(text):
    out = set()
    text = FENCE.sub("", text)
    prose = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            for cell in line.strip().strip("|").split("|"):
                cell = norm(cell)
                if len(cell) > 20 and not set(cell) <= set("-: "):
                    out.add(cell)
        else:
            prose.append(line)
    for block in re.split(r"\n\s*\n", "\n".join(prose)):
        # one block is a paragraph or a list; split list items apart first
        for item in re.split(r"\n(?=\s*(?:[-*]|\d+\.)\s)", block):
            for s in SPLIT.split(norm(item)):
                if len(s) > 3:
                    out.add(s)
    return out


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          text=True, encoding="utf-8", check=True).stdout


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    ref = sys.argv[1]
    old = {}
    for path in git("ls-tree", "-r", "--name-only", ref, "manual").split():
        if path.endswith(".md"):
            for s in sentences(git("show", f"{ref}:{path}")):
                old.setdefault(s, path)
    now = set()
    for page in (ROOT / "manual").rglob("*.md"):
        now |= sentences(page.read_text(encoding="utf-8"))
    gone = sorted((path, s) for s, path in old.items() if s not in now)
    for path, s in gone:
        print(f"{path}: {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
