"""
Which pages the static archive contains, and how links in the rendered
HTML map onto the files written to ``BUILD_DIR``.

The model list is the same one the site navigation uses (entity types from
``tibschol_entity_ctypes``, relation types from ``relation_content_types``),
so the archive offers exactly the browse pages the live site offers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import parse_qs, urljoin, urlsplit

from apis_core.apis_entities.utils import get_entity_classes
from apis_core.relations.models import Relation
from apis_core.relations.utils import relation_content_types
from django.urls import reverse

from apis_ontology.models import Excerpts

# Read-only pages outside the generic entity views.
STATIC_ROUTES = ["/", "/imprint/", "/apis/datamodel/"]

# Routes that return JSON. Written to a fixed file name, because the static
# host has no way to serve ``/x/`` as ``x.json``.
JSON_ROUTES = {
    "/apis/export-relations-json/": "/apis/export-relations-json.json",
}


def canonical(path: str) -> str:
    """The URL a page is published under: always with a trailing slash."""
    return path if path.endswith("/") else path + "/"


@dataclass
class ArchivePlan:
    models: list[type] = field(default_factory=list)
    list_routes: list[str] = field(default_factory=list)
    detail_routes: list[str] = field(default_factory=list)
    excerpt_routes: list[str] = field(default_factory=list)


def archived_models() -> list[type]:
    candidates = [
        *get_entity_classes(),
        *(ct.model_class() for ct in relation_content_types()),
        Relation,
    ]
    unique: dict[str, type] = {}
    for model in candidates:
        if model is not None:
            unique.setdefault(model._meta.label_lower, model)
    return [unique[key] for key in sorted(unique)]


def build_plan() -> ArchivePlan:
    plan = ArchivePlan(models=archived_models())
    for model in plan.models:
        plan.list_routes.append(model.get_listview_url())
        for pk in model.objects.values_list("pk", flat=True).order_by("pk"):
            plan.detail_routes.append(
                reverse("apis_core:generic:detail", args=[model, pk])
            )
    for xml_id in Excerpts.objects.order_by("xml_id").values_list("xml_id", flat=True):
        if "/" in xml_id:
            # The browser fetches this route; the URL pattern cannot carry a slash.
            continue
        plan.excerpt_routes.append(reverse("excerpts_view", args=[xml_id, "tei"]))
    return plan


class ArchiveRouting:
    """
    Decides, for every internal link in a rendered page, whether it points to
    a file the archive writes, and if so which file. Links that point to
    anything else (login, edit, search, sort, export, ...) are dropped.
    """

    def __init__(self, plan: ArchivePlan):
        self.list_urls = {canonical(route) for route in plan.list_routes}
        self.planned = (
            set(STATIC_ROUTES)
            | self.list_urls
            | {canonical(route) for route in plan.detail_routes}
        )
        self.json_urls = dict(JSON_ROUTES)
        # Filled in by the list builder before it rewrites a list's pages.
        self.list_max_page: dict[str, int] = {}

    def static_url_for(self, href: str, page_url: str) -> str | None:
        """
        Return the archive URL for ``href`` (as written on ``page_url``), or
        ``None`` if the link has no archive target.
        """
        absolute = urljoin(page_url, href.strip())
        parts = urlsplit(absolute)
        if parts.scheme or parts.netloc:
            return href  # external link, leave it alone

        path = canonical(parts.path or page_url)
        if path in self.json_urls:
            return self.json_urls[path]

        query = parse_qs(parts.query, keep_blank_values=True)
        if set(query) - {"page"}:
            return None  # sort, filter, export, ... have no static equivalent
        fragment = f"#{parts.fragment}" if parts.fragment else ""

        if "page" in query:
            if path not in self.list_max_page:
                return None
            try:
                page = int(query["page"][0])
            except ValueError:
                return None
            if not 1 <= page <= self.list_max_page[path]:
                return None
            return (path if page == 1 else f"{path}page/{page}/") + fragment

        if path in self.planned:
            return path + fragment
        return None
