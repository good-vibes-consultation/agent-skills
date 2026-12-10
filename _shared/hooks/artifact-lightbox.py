#!/usr/bin/env python3
"""
PreToolUse(Artifact) hook — every published page that shows media gets the shared lightbox.

Before an Artifact publish of an .html file, if the page contains an <img>, <video>, <svg>,
<canvas> or <picture> and does not already carry the lightbox (marker `data-lightbox-root`),
append `_shared/artifact-lightbox.html` to the file so the publish ships it. Clicking any
asset then opens it in a modal with full screen, 1:1 zoom and prev/next. A page carrying an
older snippet (lower `data-lightbox-root="<n>"`, or none) gets the current one in its place.

CLI: `artifact-lightbox.py --inject <file.html> [...]` does the same to files by hand (Codex,
retrofits). Prints the files it changed.

exit 0 always (never blocks a publish); a systemMessage says when it injected.
"""

import json
import re
import sys
from pathlib import Path

SNIPPET = Path(__file__).resolve().parent.parent / "artifact-lightbox.html"
MARKER = "data-lightbox-root"
MEDIA = re.compile(r"<(img|video|svg|canvas|picture)\b", re.I)
VERSION_RE = re.compile(r'data-lightbox-root="(\d+)"')
START = "<!-- artifact-lightbox"


def snippet_version(text: str) -> int:
    m = VERSION_RE.search(text)
    return int(m.group(1)) if m else 1


def strip_old(text: str) -> str:
    """Remove an earlier copy of the snippet (comment … closing </script>) so a newer one replaces it."""
    start = text.find(START)
    if start < 0:
        return text
    tail = text.find("})();", start)
    end = text.find("</script>", tail if tail >= 0 else start)
    if end < 0:
        return text
    return text[:start] + text[end + len("</script>"):]


def inject(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    if not MEDIA.search(text):
        return False
    snippet = SNIPPET.read_text(encoding="utf-8")
    if MARKER in text:
        if snippet_version(text) >= snippet_version(snippet):
            return False
        text = strip_old(text)  # older viewer: upgrade in place
    body = text.rstrip("\n")
    # Keep a closing </body></html> (a page saved from a read) after the snippet.
    m = re.search(r"\s*</body>\s*(</html>\s*)?$", body, re.I)
    if m:
        body = body[: m.start()] + "\n" + snippet + body[m.start():]
    else:
        body = body + "\n" + snippet
    path.write_text(body + "\n", encoding="utf-8")
    return True


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--inject":
        for arg in sys.argv[2:]:
            p = Path(arg)
            print(f"{'injected' if inject(p) else 'unchanged'}: {p}")
        return 0
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    tool_input = data.get("tool_input") or {}
    if tool_input.get("action", "publish") != "publish" or tool_input.get("asset"):
        return 0
    raw = tool_input.get("file_path") or ""
    if not raw.lower().endswith(".html"):
        return 0
    path = Path(raw)
    if not path.is_file():
        return 0
    if inject(path):
        print(json.dumps({"systemMessage": f"artifact-lightbox: added the media viewer to {path.name} (click any image, video or chart to open it full-size; F = full screen)."}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
