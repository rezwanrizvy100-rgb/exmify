"""Copy MCQs from many uploaded pictures into the question bank, in the background."""
import csv
import io
import logging
from concurrent.futures import ThreadPoolExecutor

from django.db import connection

from . import ai_questions, papers
from .auto_questions import verified
from .question_import import COLUMNS, ImportProblem, import_questions

log = logging.getLogger(__name__)
_queue = ThreadPoolExecutor(max_workers=1)
PROMPT = ('Copy every multiple-choice question in these page images exactly as printed, in order. '
          'Do not write new questions or change wording or options. Skip any question that needs a '
          'figure or cannot be read clearly. Work out the correct option for each. If questions share a passage, repeat its full text and data in each of them. If questions share a passage, repeat its full text and data in each of them.')


def queue(files, subject, chapter):
    """files is a list of (name, page images)."""
    for name, pages in files:
        _queue.submit(_run, name, pages, subject, chapter)


def _run(name, pages, subject, chapter):
    try:
        found, added = read(pages, subject, chapter)
        log.warning('Bulk upload %s: found %s, added %s', name, found, added)
    except Exception as error:
        log.warning('Bulk upload %s FAILED, upload it again later: %s', name, error)
    finally:
        connection.close()


def read(pages, subject, chapter):
    rows = ai_questions._ask(PROMPT, pages, ai_questions.SCHEMA)
    added = 0
    for row in verified(rows) if rows else []:
        out = io.StringIO()
        writer = csv.DictWriter(out, COLUMNS, lineterminator='\n', extrasaction='ignore')
        writer.writeheader()
        writer.writerow({**row, 'subject': subject.code, 'chapter': chapter, 'marks': 1})
        try:
            added += import_questions(out.getvalue().encode())[0]
        except ImportProblem:
            pass
    return len(rows), added
