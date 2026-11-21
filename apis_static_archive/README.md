# apis_static_archive

Builds a static, server-free copy of an apis-core project: a folder of HTML, JSON and
static assets that browses without a database, login, or write actions. Pages are rendered
by apis-core's own views as an anonymous visitor would see them, then rewritten so that
every link resolves to a file in the output.

Files are written with [django-bakery](https://django-bakery.readthedocs.io/).

## Install

Add the app to `INSTALLED_APPS` next to `bakery`:

```python
INSTALLED_APPS += ["bakery", "apis_static_archive"]
```

## Build and check

```sh
python manage.py build                    # writes BUILD_DIR
python manage.py check_static_archive     # fails if any internal link has no file
python -m http.server -d build/static_archive 8000
```

The build clears `BUILD_DIR` and writes, in order: the static pages, every list page
(including `page/N/`), every detail page for each archived model, and the excerpt files.
It reads the database and does not write to it.

## Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `BUILD_DIR` | (required) | Output folder |
| `BAKERY_VIEWS` | (required) | Set to the four classes in `apis_static_archive.views` |
| `STATIC_ARCHIVE_ALLOW_ANONYMOUS` | `True` | Enable anonymous views for the build run only |
| `STATIC_ARCHIVE_STATIC_ROUTES` | `["/"]` | Read-only pages outside the generic views to archive |
| `STATIC_ARCHIVE_JSON_ROUTES` | `{}` | JSON routes, mapped to the file they are written to |
| `STATIC_ARCHIVE_EXCERPTS` | `None` | Per-object JSON that the front end fetches: `{"model", "url_name", "render_style"}`. `model` is an `app_label.Model` with an `xml_id` field. |

Example:

```python
BAKERY_VIEWS = [
    "apis_static_archive.views.StaticPagesArchive",
    "apis_static_archive.views.EntityListsArchive",
    "apis_static_archive.views.EntityDetailsArchive",
    "apis_static_archive.views.ExcerptsArchive",
]
BUILD_DIR = "/path/to/build/static_archive"
STATIC_ARCHIVE_STATIC_ROUTES = ["/", "/imprint/"]
STATIC_ARCHIVE_JSON_ROUTES = {"/apis/export-relations-json/": "/apis/export-relations-json.json"}
STATIC_ARCHIVE_EXCERPTS = None  # or the dict shown in the table above
```

## What is archived

- **Entities and relations:** every model in `get_entity_classes()`, every type from
  `relation_content_types()`, and `Relation`. Each gets a list page and a detail page per row.
  This is the same set the site navigation offers.
- **Routes in the settings above.**

## What is dropped

Links to anything without a static equivalent are removed, not left broken. This covers
login, admin, create/edit/delete, history, htmx actions, forms, search, and sort, filter and
export query strings. Pagination links become `page/N/` directories.

## Visibility

The live site hides everything from anonymous visitors when `APIS_ANON_VIEWS_ALLOWED` is
false. With `STATIC_ARCHIVE_ALLOW_ANONYMOUS = True`, the build turns that on for its own run
only, using `override_settings`. The live setting is not changed.

**Risk:** the archive publishes everything an anonymous visitor could see. Check fields such
as `notes`, `review` or `comments` before publishing an archive outside the machine.

## Known limits

- The output uses root-relative URLs, so it must be served from the domain root.
- Templates load jQuery, Bootstrap, Leaflet and htmx from CDNs, so the archive needs internet
  access to render fully.
- Rendering is in-process via `RequestFactory`, so middleware (debug toolbar, history,
  `ALLOWED_HOSTS`) is skipped. The rewriter depends on apis-core's pagination and icon markup.

## Tests

```sh
python manage.py test apis_static_archive
```

The tests need no database.
