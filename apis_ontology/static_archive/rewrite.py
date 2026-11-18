"""
Make a rendered page work as a static file.

- ``<form>`` elements are removed: the archive has no server to submit to.
- htmx attributes (``hx-get``, ``hx-delete``, ...) are removed for the same reason.
- Internal ``<a href>`` links are rewritten to their archive URL (see
  ``ArchiveRouting``). Links with no archive target lose their ``href`` but
  keep their text.
"""

from __future__ import annotations

from typing import cast
from urllib.parse import parse_qs, urljoin, urlsplit

import lxml.html

from apis_ontology.static_archive.plan import ArchiveRouting, canonical


def parse(html: bytes) -> lxml.html.HtmlElement:
    # Decode explicitly. lxml's own charset sniffing reads the <meta charset>
    # only after the (non-ASCII) <title>, and falls back to Latin-1.
    return lxml.html.document_fromstring(html.decode("utf-8"))


def pagination_max(html: bytes, list_url: str) -> int:
    """Highest ``?page=N`` value linked from a list page (1 if there is no pagination)."""
    doc = parse(html)
    highest = 1
    for anchor in doc.xpath("//a[@href]"):
        parts = urlsplit(urljoin(list_url, anchor.get("href")))
        if canonical(parts.path) != list_url:
            continue
        values = parse_qs(parts.query).get("page", [])
        if values and values[0].isdigit():
            highest = max(highest, int(values[0]))
    return highest


def _is_icon_control(anchor: lxml.html.HtmlElement) -> bool:
    """True for a link that is only an icon (Material Symbols) or has no text."""
    if not anchor.text_content().strip():
        return True
    return any(
        "material-symbols" in (element.get("class") or "") for element in anchor.iter()
    )


def rewrite_html(html: bytes, page_url: str, routing: ArchiveRouting) -> bytes:
    doc = parse(html)

    for form in doc.xpath("//form"):
        form.drop_tree()

    for element in doc.iter():
        if not isinstance(element.tag, str):
            continue  # comments and processing instructions
        for name in list(element.attrib):
            if name.startswith("hx-"):
                del element.attrib[name]

    for anchor in doc.xpath("//a[@href]"):
        target = routing.static_url_for(anchor.get("href"), page_url)
        if target is not None:
            anchor.set("href", target)
        elif _is_icon_control(anchor):
            # An icon or empty control for an action that does not exist here.
            anchor.drop_tree()
        else:
            # A text link to something not in the archive: keep the text only.
            anchor.drop_tag()

    # With encoding="utf-8" lxml always returns bytes.
    return cast(
        bytes,
        lxml.html.tostring(
            doc, method="html", encoding="utf-8", doctype="<!DOCTYPE html>"
        ),
    )
