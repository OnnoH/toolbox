"""ONN-574: every relative link and image in the notes points at a file.

The recipes live in recipes/ but the screenshots live in images/ at the repo
root, so an image path copied from the README (images/...) resolves to
recipes/images/... and renders as a broken image on GitHub, on the Forgejo
mirror and on docs.de-frederik.lan. One test over all of the Markdown, so the
next copied path is caught here instead of in a docs build.

Links with a scheme (https:, mailto:) and bare anchors are someone else's
problem; only paths this repo can check are checked.
"""

import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

REPO = Path(__file__).resolve().parent.parent

# [text](target), ![alt](target), an optional <...> around the target and an
# optional "title" after it.
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def markdown_files():
    out = subprocess.run(
        ["git", "ls-files", "-z", "*.md", "*.markdown"],
        capture_output=True, text=True, check=True, cwd=REPO,
    ).stdout
    return sorted(Path(name) for name in out.split("\0") if name)


def local_links():
    for relative in markdown_files():
        text = (REPO / relative).read_text(encoding="utf-8")
        for match in LINK.finditer(text):
            target = match.group(1)
            if SCHEME.match(target) or target.startswith("#"):
                continue
            path = target.split("#")[0].split("?")[0]
            if path:
                yield relative, target, path


CASES = list(local_links())


def test_the_markdown_has_links_to_check():
    """A regex that stops matching would make every test below pass."""
    assert len(CASES) > 30, f"only {len(CASES)} local links found; regex broken?"


@pytest.mark.parametrize(
    ("page", "target", "path"), CASES,
    ids=[f"{page}:{target}" for page, target, path in CASES],
)
def test_a_local_link_resolves_to_a_file(page, target, path):
    resolved = (REPO / page).parent / unquote(path)
    assert resolved.exists(), (
        f"ONN-574: {page} links to {target}, which resolves to "
        f"{resolved.relative_to(REPO)}, and that does not exist"
    )
