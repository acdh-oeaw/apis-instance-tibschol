from pathlib import Path

from apis_acdhch_default_settings.settings import *

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

if DEBUG:
    INSTALLED_APPS += ["debug_toolbar"]
    MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")
    INTERNAL_IPS = [
        "127.0.0.1",
    ]


ROOT_URLCONF = "apis_ontology.urls"
CSRF_TRUSTED_ORIGINS = [
    "https://tibschol.acdh-ch.oeaw.ac.at",
    "https://tibschol.acdh-ch-dev.oeaw.ac.at",
]

EXTRA_APPS = [
    "django.contrib.postgres",
    "django_interval",
    "apis_core.uris",
    "apis_core.documentation",
    "apis_advanced_search",
    "bakery",
    "apis_static_archive",
]

for app in EXTRA_APPS:
    if app not in INSTALLED_APPS:
        INSTALLED_APPS.append(app)


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[%(levelname)-8s %(asctime)s] %(name)-6s %(message)s",
            "datefmt": "%y-%m-%d %H:%M %Z",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "DEBUG",
    },
}

LOG_LIST_NOSTAFF_EXCLUDE_APP_LABELS = ["admin", "sessions", "auth"]

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    },
}

DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True

MIDDLEWARE += [
    "simple_history.middleware.HistoryRequestMiddleware",
]

GIT_REPOSITORY_URL = "https://github.com/acdh-oeaw/apis-instance-tibschol"
APIS_ANON_VIEWS_ALLOWED = False
EXPORT_FORMATS = ("csv", "xlsx")
# Static archive (apis_static_archive, built on django-bakery).
# Build with: python manage.py build. Check with: python manage.py check_static_archive
# See apis_static_archive/README.md.
BUILD_DIR = str(Path(__file__).resolve().parents[2] / "build" / "static_archive")
BAKERY_VIEWS = [
    "apis_static_archive.views.StaticPagesArchive",
    "apis_static_archive.views.EntityListsArchive",
    "apis_static_archive.views.EntityDetailsArchive",
    "apis_static_archive.views.ExcerptsArchive",
]
# The live site hides content from anonymous visitors. The archive build
# enables anonymous views for its own run only (see apis_static_archive/README.md).
STATIC_ARCHIVE_ALLOW_ANONYMOUS = True
STATIC_ARCHIVE_STATIC_ROUTES = ["/", "/imprint/", "/apis/datamodel/"]
STATIC_ARCHIVE_JSON_ROUTES = {
    "/apis/export-relations-json/": "/apis/export-relations-json.json",
}
STATIC_ARCHIVE_EXCERPTS = {
    "model": "apis_ontology.Excerpts",
    "url_name": "excerpts_view",
    "render_style": "tei",
}

DJANGO_TABLES2_TEMPLATE = "django_tables2/bootstrap5-responsive.html"
DJANGO_TABLES2_TABLE_ATTRS = {
    "class": "table table-striped table-hover",
}
