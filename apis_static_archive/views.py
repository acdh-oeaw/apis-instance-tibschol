"""
Buildable views for django-bakery's ``build`` command.

Each class in ``settings.BAKERY_VIEWS`` writes one part of the archive:

- ``StaticPagesArchive``: the pages in ``STATIC_ARCHIVE_STATIC_ROUTES`` and the
  JSON files in ``STATIC_ARCHIVE_JSON_ROUTES``
- ``EntityListsArchive``: every list page, with its ``?page=N`` pages
- ``EntityDetailsArchive``: every detail page
- ``ExcerptsArchive``: the per-object JSON set in ``STATIC_ARCHIVE_EXCERPTS``

Bakery's build command calls ``build_method()`` on each. Pages are rendered by
``render.render_route`` (which runs apis-core's own views), then passed through
``rewrite.rewrite_html`` and written with bakery's file helpers.
"""

from __future__ import annotations

import logging

from bakery.views import BuildableMixin

from apis_static_archive.plan import ArchiveRouting, build_plan, canonical
from apis_static_archive.render import archive_visibility, render_route
from apis_static_archive.rewrite import pagination_max, rewrite_html

logger = logging.getLogger(__name__)


class ArchiveBuilder(BuildableMixin):
    """Shared plumbing for the archive build classes."""

    def __init__(self) -> None:
        self.skipped: list[str] = []
        self.written = 0

    @property
    def build_method(self):
        return self.build_archive

    def build_archive(self) -> None:
        with archive_visibility():
            self.build()
        logger.info(
            "%s: wrote %d files, skipped %d",
            type(self).__name__,
            self.written,
            len(self.skipped),
        )

    def build(self) -> None:
        raise NotImplementedError

    def render_page(self, route: str, page: int | None = None) -> bytes | None:
        """Render ``route``; return the body if it is a 200, otherwise record a skip."""
        try:
            response = render_route(route, page)
        except Exception:
            logger.exception("Static archive: rendering %s failed", route)
            self.skipped.append(route)
            return None
        if response.status_code != 200:
            logger.warning(
                "Static archive: %s returned %s, not archived",
                route,
                response.status_code,
            )
            self.skipped.append(route)
            return None
        return response.content

    def write_html(self, url: str, body: bytes) -> None:
        """Write a page at ``url`` (with trailing slash) as ``<url>/index.html``."""
        self.write_raw(url.lstrip("/") + "index.html", body)

    def write_raw(self, relative_path: str, body: bytes) -> None:
        output_path = self.get_output_path(relative_path)
        self._prep_output_directory(output_path)
        self.build_file(output_path, body)
        self.written += 1


class StaticPagesArchive(ArchiveBuilder):
    def build(self) -> None:
        plan = build_plan()
        routing = ArchiveRouting(plan)
        for route in plan.static_routes:
            body = self.render_page(route)
            if body is None:
                continue
            url = canonical(route)
            self.write_html(url, rewrite_html(body, url, routing))

        for route, target in plan.json_routes.items():
            body = self.render_page(route)
            if body is not None:
                self.write_raw(target.lstrip("/"), body)


class EntityListsArchive(ArchiveBuilder):
    def build(self) -> None:
        plan = build_plan()
        routing = ArchiveRouting(plan)
        for route in plan.list_routes:
            url = canonical(route)
            body = self.render_page(route)
            if body is None:
                continue
            # The first page links to the others, so the page count comes from it.
            routing.list_max_page[url] = pagination_max(body, url)
            self.write_html(url, rewrite_html(body, url, routing))

            for page in range(2, routing.list_max_page[url] + 1):
                page_url = f"{url}page/{page}/"
                page_body = self.render_page(route, page)
                if page_body is not None:
                    self.write_html(
                        page_url, rewrite_html(page_body, page_url, routing)
                    )


class EntityDetailsArchive(ArchiveBuilder):
    def build(self) -> None:
        plan = build_plan()
        routing = ArchiveRouting(plan)
        for route in plan.detail_routes:
            body = self.render_page(route)
            if body is None:
                continue
            url = canonical(route)
            self.write_html(url, rewrite_html(body, url, routing))


class ExcerptsArchive(ArchiveBuilder):
    def build(self) -> None:
        for route in build_plan().excerpt_routes:
            body = self.render_page(route)
            if body is not None:
                # Routed with a trailing slash, but the browser fetches it without
                # one (see the excerpt viewer script), so the file is stored without it.
                self.write_raw(route.strip("/"), body)
