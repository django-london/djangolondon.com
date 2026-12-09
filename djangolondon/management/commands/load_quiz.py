from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_slug

from djangolondon.models import Quiz
from djangolondon.receivers import load_quiz


class Command(BaseCommand):
    help = (
        "Create or update a quiz from a TOML file, in the data/quizzes/ format,"
        " without committing it. The quiz is created unpublished, so its"
        " answers stay secret until it has been played. Run it again with an"
        " edited file to update the quiz."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "path",
            help="The TOML file to load, or - to read it from standard input.",
        )
        parser.add_argument(
            "--slug",
            help="The quiz’s slug. Defaults to the file name, without .toml.",
        )

    def handle(self, *args, path, slug, **options):
        if path == "-":
            if slug is None:
                raise CommandError("Pass --slug when reading from standard input.")
            text = sys.stdin.read()
        else:
            file = Path(path)
            slug = slug or file.stem
            try:
                text = file.read_text()
            except OSError as exc:
                raise CommandError(f"Could not read {path}: {exc}") from exc

        try:
            validate_slug(slug)
        except ValidationError:
            raise CommandError(f"Invalid slug: {slug!r}") from None

        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise CommandError(f"Invalid TOML: {exc}") from exc

        existing = Quiz.objects.filter(slug=slug).first()
        if existing is not None and existing.imported:
            raise CommandError(
                f"Quiz {slug!r} comes from data/quizzes/{slug}.toml,"
                " so edit that file instead."
            )

        try:
            quiz = load_quiz(slug, data, imported=False)
        except KeyError as exc:
            raise CommandError(f"Missing key: {exc}") from exc
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        action = "Updated" if existing else "Created"
        published = "published" if quiz.published else "unpublished"
        self.stdout.write(
            f"{action} {published} quiz {quiz.slug!r} with"
            f" {quiz.questions.count()} questions."
        )
