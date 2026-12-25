"""Write MCQ drafts with Google Gemini. Nothing is saved here: the teacher reviews the CSV first."""
import base64
import csv
import io
import json
import os
import urllib.error
import urllib.request

from .mathtext import clean
from .question_import import COLUMNS

MAX_QUESTIONS = 40


class AIProblem(Exception):
    pass


_FIELDS = ['question', 'option_a', 'option_b', 'option_c', 'option_d', 'correct']
URL = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['questions'],
    'properties': {'questions': {'type': 'array', 'items': {
        'type': 'object', 'additionalProperties': False, 'required': _FIELDS,
        'properties': {**{f: {'type': 'string'} for f in _FIELDS},
                       'correct': {'type': 'string', 'enum': ['A', 'B', 'C', 'D']}},
    }}},
}


def _ask(prompt, pages, schema):
    """Send one request to Gemini and return its list of questions."""
    key = os.getenv('GEMINI_API_KEY')
    if not key:
        raise AIProblem('Add GEMINI_API_KEY to backend/.env and restart the server.')
    content = [{'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(p).decode()}}
               for p in pages]
    prompt += ('\n\nThis replaces any earlier rule about plain text. Write maths as LaTeX between single $ '
               'signs (powers, subscripts, fractions, integrals, vectors, pmatrix matrices). Write chemical '
               'formulas and reactions as $\\ce{...}$. Where an organic structure matters, write '
               '[[smiles:SMILES]], for example [[smiles:c1ccccc1O]].')
    content.append({'text': prompt})
    body = {'contents': [{'parts': content}],
            'generationConfig': {'responseMimeType': 'application/json', 'responseJsonSchema': schema}}
    request = urllib.request.Request(
        URL.format(os.getenv('AI_MODEL') or 'gemini-3.8-flash'), json.dumps(body).encode(),
        {'Content-Type': 'application/json', 'x-goog-api-key': key})

    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 429:
            raise AIProblem('Free limit reached. Wait a while and try again.')
        raise AIProblem(f'The AI request failed ({error.code}): {error.read().decode(errors="replace")[:300]}')
    except (OSError, ValueError) as error:
        raise AIProblem(f'Could not reach the AI: {error}')

    try:
        candidate = reply['candidates'][0]
        if candidate.get('finishReason') != 'STOP':
            raise AIProblem('The AI did not finish. Ask for fewer questions or give less material.')
        text = ''.join(p.get('text', '') for p in candidate['content']['parts'] if not p.get('thought'))
        items = json.loads(text)['questions']
    except (ValueError, KeyError, IndexError, TypeError):
        raise AIProblem('The AI reply could not be read. Try again.')

    return [{k: clean(v) if isinstance(v, str) else v for k, v in item.items()} for item in items]


def generate_csv(subject, chapter, count, language, instructions='', source='', pages=()):
    """Returns CSV text in the same format as the CSV upload. pages are JPEG bytes."""
    prompt = (f'Write {count} multiple-choice questions for HSC students in Bangladesh.\n'
              f'Subject: {subject.name}\nChapter: {chapter or "any"}\nLanguage: {language}\n'
              'Each needs four different options (under 500 characters) with exactly one correct. '
              'Vary which letter is correct. No "all of the above". Do not repeat questions. '
              'Check each answer, especially calculations. Use plain text, not LaTeX.\n')
    if source or pages:
        prompt += 'Base the questions only on the supplied material (text and/or page images).\n'
    if instructions:
        prompt += f'Teacher\'s instructions: {instructions}\n'
    if source:
        prompt += f'\nMaterial:\n{source}'
    items = _ask(prompt, pages, SCHEMA)

    out = io.StringIO()
    writer = csv.DictWriter(out, COLUMNS, lineterminator='\n')
    writer.writeheader()
    for item in items[:count]:
        writer.writerow({**item, 'subject': subject.code, 'chapter': chapter, 'marks': 1})
    return out.getvalue()


CQ_FIELDS = ['stem', 'ka', 'kha', 'ga', 'gha', 'answer_ka', 'answer_kha', 'answer_ga', 'answer_gha']
CQ_SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['questions'],
    'properties': {'questions': {'type': 'array', 'items': {
        'type': 'object', 'additionalProperties': False, 'required': CQ_FIELDS,
        'properties': {f: {'type': 'string'} for f in CQ_FIELDS},
    }}},
}


def generate_cq(subject, chapter, count, language, instructions='', source='', pages=()):
    """Returns a list of creative questions with model answers."""
    prompt = (f'Write {count} HSC creative questions (CQ) in Bangladesh board style.\n'
              f'Subject: {subject.name}\nChapter: {chapter or "any"}\nLanguage: {language}\n'
              'Each has a stem (উদ্দীপক) with all needed data, then four parts: ka (knowledge, 1 mark), '
              'kha (understanding, 2), ga (application, 3), gha (higher ability, 4). Give a model '
              'answer for each part and check all calculations. Do not rely on figures. '
              'Use plain text, not LaTeX.\n')
    if source or pages:
        prompt += 'Base the questions only on the supplied material.\n'
    if instructions:
        prompt += f'Teacher\'s instructions: {instructions}\n'
    if source:
        prompt += f'\nMaterial:\n{source}'
    return _ask(prompt, pages, CQ_SCHEMA)[:count]
