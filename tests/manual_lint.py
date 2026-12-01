"""Check every link into and inside the manual.

Manual pages link to each other as `page.md#anchor`; kit files (skills,
READMEs, CONFIG.BAT, launcher messages) link to the generated pages as
`docs/page.html#anchor`. Anchors are taken from the same markdown
rendering scripts/build_manual.py uses, so a renamed heading fails here.
"""
import re
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "manual"
EXTENSIONS = ["tables", "fenced_code", "toc", "sane_lists"]

FENCE = re.compile(r"^```.*?^```", re.M | re.S)
MD_LINK = re.compile(r"\]\(([^)\s]+)\)")
KIT_LINK = re.compile(r"docs[\\/]([A-Za-z0-9_./\\-]+?)\.html(?:#([A-Za-z0-9_-]+))?")


def anchors_of(path, cache):
    if path not in cache:
        html = markdown.markdown(path.read_text(encoding="utf-8"),
                                 extensions=EXTENSIONS)
        cache[path] = set(re.findall(r'id="([^"]+)"', html))
    return cache[path]


def check_target(target, anchor, cache):
    """Return a failure reason, or None."""
    if not target.is_file():
        return "no such page"
    if anchor and target.suffix == ".md" and anchor not in anchors_of(target, cache):
        return f"no anchor #{anchor}"
    return None


def manual_links(cache):
    failures, count = [], 0
    for page in sorted(MANUAL.rglob("*.md")):
        text = FENCE.sub("", page.read_text(encoding="utf-8"))
        for link in MD_LINK.findall(text):
            if re.match(r"[a-z]+:", link):
                continue
            path, _, anchor = link.partition("#")
            target = (page.parent / path).resolve() if path else page
            count += 1
            why = check_target(target, anchor, cache)
            if why:
                failures.append(f"{page.relative_to(ROOT).as_posix()}: {link} - {why}")
    return failures, count


def kit_links(cache):
    failures, count = [], 0
    files = subprocess.run(["git", "ls-files", "authoring-kit"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split()
    for name in files:
        # docs/ is the generated manual; tools/ is third-party.
        if name.startswith(("authoring-kit/docs/", "authoring-kit/tools/vidtools/")):
            continue
        path = ROOT / name
        if not path.is_file() or path.stat().st_size > 2_000_000:
            continue
        data = path.read_bytes()
        if b"\0" in data:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for page, anchor in KIT_LINK.findall(text):
            page = page.replace("\\", "/")
            count += 1
            why = check_target(MANUAL / f"{page}.md", anchor, cache)
            if why:
                ref = f"docs/{page}.html" + (f"#{anchor}" if anchor else "")
                failures.append(f"{name}: {ref} - {why}")
    return failures, count


def main():
    cache = {}
    failures, n1 = manual_links(cache)
    more, n2 = kit_links(cache)
    failures += more
    if failures:
        print("MANUAL LINT FAILED\n")
        for f in failures:
            print("  " + f)
        print(f"\n{len(failures)} problem(s)")
        return 1
    print(f"manual lint: {n1 + n2} links clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
