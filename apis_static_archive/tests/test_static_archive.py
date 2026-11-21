"""Link routing and HTML rewriting for the static archive. No database needed."""

from django.test import SimpleTestCase

from apis_static_archive.plan import ArchivePlan, ArchiveRouting
from apis_static_archive.rewrite import pagination_max, rewrite_html

LIST = "/apis/apis_ontology.person/"
DETAIL = "/apis/apis_ontology.person/5"
DETAIL_URL = "/apis/apis_ontology.person/5/"
STATIC_ROUTES = ["/", "/imprint/", "/apis/datamodel/"]
JSON_ROUTES = {"/apis/export-relations-json/": "/apis/export-relations-json.json"}


def make_routing(list_max_page: int = 3) -> ArchiveRouting:
    plan = ArchivePlan(
        list_routes=[LIST],
        detail_routes=[DETAIL],
        static_routes=STATIC_ROUTES,
        json_routes=JSON_ROUTES,
    )
    routing = ArchiveRouting(plan)
    routing.list_max_page[LIST] = list_max_page
    return routing


class ArchiveRoutingTests(SimpleTestCase):
    def test_detail_link_gets_trailing_slash(self):
        routing = make_routing()
        self.assertEqual(routing.static_url_for(DETAIL, LIST), DETAIL_URL)

    def test_pagination_links_map_to_page_directories(self):
        routing = make_routing(list_max_page=3)
        self.assertEqual(routing.static_url_for("?page=1", LIST), LIST)
        self.assertEqual(routing.static_url_for("?page=2", LIST), f"{LIST}page/2/")
        self.assertEqual(routing.static_url_for("?page=3", LIST), f"{LIST}page/3/")

    def test_pagination_beyond_the_last_page_is_dropped(self):
        routing = make_routing(list_max_page=3)
        self.assertIsNone(routing.static_url_for("?page=4", LIST))
        self.assertIsNone(routing.static_url_for("?page=0", LIST))
        self.assertIsNone(routing.static_url_for("?page=abc", LIST))

    def test_sort_and_filter_links_are_dropped(self):
        routing = make_routing()
        self.assertIsNone(routing.static_url_for("?sort=name", LIST))
        self.assertIsNone(routing.static_url_for("?page=2&sort=name", LIST))

    def test_unknown_routes_are_dropped(self):
        routing = make_routing()
        self.assertIsNone(routing.static_url_for("/accounts/login/", LIST))
        self.assertIsNone(
            routing.static_url_for("/apis/apis_ontology.person/5/delete/", LIST)
        )

    def test_external_links_are_kept(self):
        routing = make_routing()
        url = "https://www.rkts.org/rkts1/pages/detail.html?id=K12"
        self.assertEqual(routing.static_url_for(url, LIST), url)

    def test_json_route_maps_to_a_file(self):
        routing = make_routing()
        self.assertEqual(
            routing.static_url_for("/apis/export-relations-json/", "/"),
            "/apis/export-relations-json.json",
        )

    def test_json_route_without_trailing_slash_maps_to_a_file(self):
        routing = ArchiveRouting(
            ArchivePlan(json_routes={"/data/relations": "data/relations.json"})
        )
        self.assertEqual(
            routing.static_url_for("/data/relations/", "/"),
            "/data/relations.json",
        )

    def test_fragments_are_kept(self):
        routing = make_routing()
        self.assertEqual(
            routing.static_url_for("/apis/datamodel/#place", "/"),
            "/apis/datamodel/#place",
        )


class PaginationMaxTests(SimpleTestCase):
    def test_reads_highest_page_number_from_links(self):
        html = b"""<html><body>
            <a href="?page=2">2</a>
            <a href="?page=7&amp;sort=name">7</a>
            <a href="/apis/other/?page=9">elsewhere</a>
        </body></html>"""
        self.assertEqual(pagination_max(html, LIST), 7)

    def test_defaults_to_one_page(self):
        self.assertEqual(pagination_max(b"<html><body>none</body></html>", LIST), 1)


class RewriteHtmlTests(SimpleTestCase):
    def rewrite(self, body: str, page_url: str = LIST) -> str:
        html = f"<!doctype html><html><body>{body}</body></html>".encode()
        return rewrite_html(html, page_url, make_routing()).decode()

    def test_forms_and_htmx_attributes_are_removed(self):
        out = self.rewrite(
            '<form method="get"><input name="q"></form>'
            '<button hx-delete="/x/" hx-target="closest tr">Del</button>'
        )
        self.assertNotIn("<form", out)
        self.assertNotIn("hx-", out)
        self.assertIn("Del", out)

    def test_icon_only_links_for_missing_routes_are_removed(self):
        out = self.rewrite(
            '<a href="/accounts/login/"><span class="material-symbols-outlined">login</span></a>'
        )
        self.assertNotIn("login", out)
        self.assertNotIn("<a", out)

    def test_text_links_for_missing_routes_keep_their_text(self):
        out = self.rewrite('<a href="/apis/search">Search</a>')
        self.assertIn("Search", out)
        self.assertNotIn("<a", out)

    def test_internal_links_are_rewritten(self):
        out = self.rewrite(f'<a href="{DETAIL}">Phya</a>')
        self.assertIn(f'href="{DETAIL_URL}"', out)

    def test_non_ascii_text_survives_rewriting(self):
        # A title with an en dash, declared as UTF-8 after the title (as in base.html).
        html = (
            "<!doctype html><html><head><title>11th–13th c.</title>"
            '<meta charset="utf-8"></head><body></body></html>'
        ).encode()
        out = rewrite_html(html, LIST, make_routing())
        self.assertIn("11th–13th c.".encode(), out)
