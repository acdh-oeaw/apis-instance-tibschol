"""Check a built archive: every internal link and asset reference must resolve to a file."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlsplit

import lxml.html

LINK_ATTRIBUTES = {"a": "href", "link": "href", "script": "src", "img": "src"}


def check_build(build_dir: Path) -> list[tuple[str, str, str]]:
    """Return ``(page, tag, value)`` for every internal reference with no target file."""
    problems: list[tuple[str, str, str]] = []
    for page in sorted(build_dir.rglob("*.html")):
        doc = lxml.html.document_fromstring(page.read_text(encoding="utf-8"))
        for element in doc.iter():
            if not isinstance(element.tag, str):
                continue
            attribute = LINK_ATTRIBUTES.get(element.tag)
            value = element.get(attribute) if attribute else None
            if not value or not value.startswith("/") or value.startswith("//"):
                continue
            parts = urlsplit(value)
            if parts.scheme or parts.netloc:
                continue
            path = unquote(parts.path)
            target = build_dir / path.lstrip("/")
            exists = target.is_file() or (
                path.endswith("/") and (target / "index.html").is_file()
            )
            if not exists:
                problems.append((str(page.relative_to(build_dir)), element.tag, value))
    return problems
