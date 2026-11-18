from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apis_ontology.static_archive.checks import check_build


class Command(BaseCommand):
    help = (
        "Check that every internal link and asset in the built static archive "
        "points to a file. Run after `manage.py build`."
    )

    def handle(self, *args, **options):
        build_dir = Path(settings.BUILD_DIR)
        if not build_dir.is_dir():
            raise CommandError(
                f"No archive at {build_dir}. Run `manage.py build` first."
            )

        problems = check_build(build_dir)
        for page, tag, value in problems[:200]:
            self.stderr.write(f"{page}: <{tag}> {value}")
        if len(problems) > 200:
            self.stderr.write(f"... and {len(problems) - 200} more")
        if problems:
            raise CommandError(f"{len(problems)} internal references have no file.")
        self.stdout.write("All internal links and assets resolve.")
