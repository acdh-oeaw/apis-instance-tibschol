"""
Render a site route in-process, the way an anonymous visitor would see it.

The route is resolved through the project's URL configuration and its view
is called directly with a request built by ``RequestFactory``. This skips the
middleware stack, so the debug toolbar, history and audit logging, and
``ALLOWED_HOSTS`` do not affect the output.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from importlib import import_module

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponseBase
from django.test import override_settings
from django.test.client import RequestFactory
from django.urls import resolve


@contextlib.contextmanager
def archive_visibility() -> Iterator[None]:
    """
    The live site hides everything from anonymous visitors unless
    ``APIS_ANON_VIEWS_ALLOWED`` is true. The archive is meant to show what
    is public, so the build enables it for its own run only. The setting in
    the live configuration is not changed. See docs/static-archive/DECISIONS.md (D1).
    """
    if getattr(settings, "STATIC_ARCHIVE_ALLOW_ANONYMOUS", True):
        with override_settings(APIS_ANON_VIEWS_ALLOWED=True):
            yield
    else:
        yield


def render_route(route: str, page: int | None = None) -> HttpResponseBase:
    query = {"page": page} if page and page > 1 else {}
    request = RequestFactory().get(route, query, headers={"X-Bakery": "true"})
    request.user = AnonymousUser()
    # Some templates read per-visitor preferences from the session. An empty,
    # unsaved session is what a first-time visitor has, and it never touches the DB.
    request.session = import_module(settings.SESSION_ENGINE).SessionStore()
    match = resolve(route)
    # Templates such as apis-core's next_url.html read request.resolver_match,
    # which the URL handler normally sets.
    request.resolver_match = match
    response = match.func(request, *match.args, **match.kwargs)
    if hasattr(response, "render") and not getattr(response, "is_rendered", True):
        response.render()
    return response
