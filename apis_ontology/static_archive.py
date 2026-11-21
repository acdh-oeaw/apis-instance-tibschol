"""
TibSchol-specific build classes for the static archive (``apis_static_archive``).

Listed in ``BAKERY_VIEWS`` in ``settings/server_settings.py``.
"""

from __future__ import annotations

from django.urls import reverse

from apis_ontology.models import Excerpts
from apis_static_archive.views import ArchiveBuilder

# The render style the TEI viewer fetches: /apis/excerpts/<xml_id>/tei
EXCERPT_RENDER_STYLE = "tei"


class ExcerptsArchive(ArchiveBuilder):
    """Writes the excerpt JSON that the TEI viewer fetches in the browser."""

    def build(self) -> None:
        xml_ids = Excerpts.objects.order_by("xml_id").values_list("xml_id", flat=True)
        for xml_id in xml_ids:
            if "/" in xml_id:
                # The URL pattern cannot carry a slash, so the browser cannot fetch it.
                continue
            # Routed with a trailing slash, but the browser fetches it without
            # one (see the excerpt viewer script), so the file is stored without it.
            route = reverse("excerpts_view", args=[xml_id, EXCERPT_RENDER_STYLE])
            body = self.render_page(route)
            if body is not None:
                self.write_raw(route.strip("/"), body)
