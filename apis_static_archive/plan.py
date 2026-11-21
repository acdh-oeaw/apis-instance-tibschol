"""
Which pages the static archive contains, and how links in the rendered
HTML map onto the files written to ``BUILD_DIR``.

The model list is the same one the site navigation uses (``get_entity_classes()``
and ``relation_content_types()`` from apis-core), so the archive offers exactly
the browse pages the live site offers.

Project-specific routes are read from settings (see README.md):

- ``STATIC_ARCHIVE_STATIC_ROUTES``: read-only pages outside the generic views
- ``STATIC_ARCHIVE_JSON_ROUTES``: routes that return JSON, mapped to a file name
- ``STATIC_ARCHIVE_EXCERPTS``: per-object JSON fetched by the browser
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import parse_qs, urljoin, urlsplit

from apis_core.apis_entities.utils import get_entity_classes
from apis_core.relations.models import Relation
from apis_core.relations.utils import relation_content_types
from django.apps import apps
from django.conf import settings
from django.urls import reverse


def canonical(path: str) -> str:
    """The URL a page is published under: always with a trailing slash."""
    return path if path.endswith("/") else path + "/"


@dataclass
class ArchivePlan:
    models: list[type] = field(default_factory=list)
    list_routes: list[str] = field(default_factory=list)
    detail_routes: list[str] = field(default_factory=list)
    excerpt_routes: list[str] = field(default_factory=list)
    static_routes: list[str] = field(default_factory=list)
    # route -> file path (relative to BUILD_DIR), for routes that return JSON.
    # The static host cannot serve ``/x/`` as ``x.json``, so the name is fixed.
    json_routes: dict[str, str] = field(default_factory=dict)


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
    plan = ArchivePlan(
        models=archived_models(),
        static_routes=list(getattr(settings, "STATIC_ARCHIVE_STATIC_ROUTES", ["/"])),
        json_routes=dict(getattr(settings, "STATIC_ARCHIVE_JSON_ROUTES", {})),
    )
    for model in plan.models:
        plan.list_routes.append(model.get_listview_url())
        for pk in model.objects.values_list("pk", flat=True).order_by("pk"):
            plan.detail_routes.append(
                reverse("apis_core:generic:detail", args=[model, pk])
            )

    excerpts = getattr(settings, "STATIC_ARCHIVE_EXCERPTS", None)
    if excerpts:
        # The model must have an ``xml_id`` field, which is the URL argument.
        excerpt_model = apps.get_model(excerpts["model"])
        url_name = excerpts["url_name"]
        render_style = excerpts.get("render_style", "tei")
        for xml_id in excerpt_model.objects.order_by("xml_id").values_list(
            "xml_id", flat=True
        ):
            if "/" in xml_id:
                # The browser fetches this route; the URL pattern cannot carry a slash.
                continue
            plan.excerpt_routes.append(reverse(url_name, args=[xml_id, render_style]))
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
            {canonical(route) for route in plan.static_routes}
            | self.list_urls
            | {canonical(route) for route in plan.detail_routes}
        )
        self.json_urls = {canonical(route): target for route, target in plan.json_routes.items()}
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
            return "/" + self.json_urls[path].lstrip("/")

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
