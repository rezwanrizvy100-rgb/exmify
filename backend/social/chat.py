"""Private chat with an AI buddy. Nothing is saved on the server: the browser keeps the history."""
import logging
import os
import re
import threading
import uuid

from django.core.cache import cache
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import ai, pictures

KEEP = 10  # how many earlier messages the buddy gets to see
WANTS_PICTURE = re.compile(r'\b(picture|pic|image|photo|diagram|card|chart)s?\b|\b(chobi|chhobi)\b|ছবি|চিত্র', re.I)
PICTURE = ('\n\n(The site can show a real picture. After your reply, add a line with only --- and then '
           '2 to 4 English words naming what to show, for example: plant cell)')



def _fail(message, status=400):
    return Response({'error': message}, status=status)


def _answer(job_key, busy_key, student_id, text, history, wants):
    try:
        answer = ai.generate(student_id, text + (PICTURE if wants else ''), history, timeout=30,
                             limit=700 if wants else 500)
        words, _, term = answer.partition('---')
        words, term = words.strip()[:500], term.strip(' -\n').split('\n')[0]
        result = {'state': 'done', 'text': words} if words else {'state': 'error'}
        found = pictures.find(term) if wants and words and term else None
        if found:
            result['picture'] = found
    except Exception as error:  # quota used up, network trouble or a changed reply
        logging.getLogger('django.request').error('AI chat failed: %s', error)
        result = {'state': 'error'}
    finally:
        cache.delete(busy_key)
    cache.set(job_key, result, 5 * 60)


@api_view(['GET', 'POST'])
def ai_chat(request):
    user = request.user
    if request.method == 'GET':
        result = cache.get(f'chat:{user.pk}:{request.GET.get("job")}')
        return Response(result or {'state': 'error'})

    data = request.data if isinstance(request.data, dict) else {}
    student_id, messages = data.get('bot'), data.get('messages')
    if student_id not in ai.BOTS or not isinstance(messages, list) or not messages:
        return _fail('Write a message.')
    turns = []
    for message in messages[-KEEP - 1:]:
        text = message.get('text') if isinstance(message, dict) else None
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 500:
            return _fail('Each message can be up to 500 characters.')
        role = 'model' if message.get('role') == 'ai' else 'user'
        text = text.strip()
        # Without this note the buddy forgets that a picture went out with its reply.
        picture = message.get('picture')
        if role == 'model' and isinstance(picture, dict):
            text += f'\n(The site attached a picture to this reply. Credit: {str(picture.get("credit", ""))[:100]})'
        turns.append({'role': role, 'parts': [{'text': text}]})
    if turns[-1]['role'] != 'user':
        return _fail('Write a message.')
    if not os.getenv('GEMINI_API_KEY'):
        return _fail('The AI buddies are not switched on yet.', 503)

    # The server does not wait for the AI, so other students' exams are never held up.
    busy_key = f'chatbusy:{user.pk}'
    if not cache.add(busy_key, 1, 60):
        return _fail('Wait for the last reply first.', 429)
    if not ai._within_limit(user, 'chat', 30, 200):
        cache.delete(busy_key)
        return _fail('No more AI messages today. Try again tomorrow.', 429)

    last = turns.pop()['parts'][0]['text']
    while turns and turns[0]['role'] == 'model':
        turns.pop(0)
    job = uuid.uuid4().hex
    job_key = f'chat:{user.pk}:{job}'
    cache.set(job_key, {'state': 'working'}, 5 * 60)
    # A picture comes with every live-session reply, or when the student asks for one.
    wants = bool(data.get('live')) or bool(WANTS_PICTURE.search(last))
    args = (job_key, busy_key, student_id, last, turns, wants)
    if ai.SYNC:
        _answer(*args)
    else:
        threading.Thread(target=_answer, args=args, daemon=True).start()
    return Response({'job': job}, status=202)
