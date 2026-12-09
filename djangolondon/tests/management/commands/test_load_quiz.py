import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase

from djangolondon.models import Quiz

QUIZ_TOML = """
title = "Secret Quiz"
date = 2026-12-09

[[questions]]
text = "Yes?"
choices = ["Yes", "No"]
answer = "a"
"""


class LoadQuizTests(TestCase):
    def setUp(self):
        self.tmp_path = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def call_command(self, *args):
        out = StringIO()
        call_command("load_quiz", *args, stdout=out)
        return out.getvalue()

    def write(self, name, text=QUIZ_TOML):
        path = self.tmp_path / name
        path.write_text(text)
        return str(path)

    def test_creates_from_file(self):
        out = self.call_command(self.write("secret-quiz.toml"))

        assert out == "Created unpublished quiz 'secret-quiz' with 1 questions.\n"
        quiz = Quiz.objects.get(slug="secret-quiz")
        assert quiz.title == "Secret Quiz"
        assert not quiz.imported
        assert not quiz.published
        assert quiz.questions.get().text == "Yes?"

    def test_updates_from_file(self):
        path = self.write("secret-quiz.toml")
        self.call_command(path)
        Quiz.objects.filter(slug="secret-quiz").update(published=True)
        self.write("secret-quiz.toml", QUIZ_TOML.replace("Yes?", "No?"))

        out = self.call_command(path)

        assert out == "Updated published quiz 'secret-quiz' with 1 questions.\n"
        quiz = Quiz.objects.get(slug="secret-quiz")
        assert quiz.published
        assert quiz.questions.get().text == "No?"

    def test_slug_option(self):
        self.call_command(self.write("draft.toml"), "--slug", "secret-quiz")

        assert Quiz.objects.filter(slug="secret-quiz").exists()

    def test_stdin(self):
        with mock.patch("sys.stdin", StringIO(QUIZ_TOML)):
            out = self.call_command("-", "--slug", "secret-quiz")

        assert out == "Created unpublished quiz 'secret-quiz' with 1 questions.\n"

    def test_stdin_needs_slug(self):
        with self.assertRaisesMessage(
            CommandError, "Pass --slug when reading from standard input."
        ):
            self.call_command("-")

    def test_missing_file(self):
        with self.assertRaisesMessage(CommandError, "Could not read"):
            self.call_command(str(self.tmp_path / "nope.toml"))

    def test_invalid_slug(self):
        with self.assertRaisesMessage(CommandError, "Invalid slug: 'no way'"):
            self.call_command(self.write("no way.toml"))

    def test_invalid_toml(self):
        with self.assertRaisesMessage(CommandError, "Invalid TOML:"):
            self.call_command(self.write("secret-quiz.toml", "title ="))

    def test_missing_key(self):
        with self.assertRaisesMessage(CommandError, "Missing key: 'title'"):
            self.call_command(self.write("secret-quiz.toml", "date = 2026-12-09\n"))

    def test_invalid_question(self):
        text = QUIZ_TOML.replace('answer = "a"', 'answer = "c"')

        with self.assertRaisesMessage(
            CommandError, "secret-quiz question 1: answer is not a choice"
        ):
            self.call_command(self.write("secret-quiz.toml", text))

        # Rolled back, rather than left half-loaded.
        assert not Quiz.objects.filter(slug="secret-quiz").exists()

    def test_refuses_imported_quiz(self):
        with self.assertRaisesMessage(
            CommandError,
            "Quiz 'django-quiz-2025' comes from data/quizzes/django-quiz-2025.toml,"
            " so edit that file instead.",
        ):
            self.call_command(self.write("django-quiz-2025.toml"))
