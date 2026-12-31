import json
import logging
import os
from datetime import date
from secrets import compare_digest
from urllib.parse import urlsplit

from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.models import PushSubscription

# The server posts to the address a browser gives us, so only real push services are allowed.
PUSH_HOSTS = ('fcm.googleapis.com', '.push.services.mozilla.com', '.push.apple.com', '.notify.windows.com')


def allowed(endpoint):
    url = urlsplit(endpoint)
    host = url.hostname or ''
    return url.scheme == 'https' and any(
        host.endswith(h) if h.startswith('.') else host == h for h in PUSH_HOSTS)


SWEET = [
    ('One small step', 'Even 10 minutes today counts. EXMIFY is here when you are ready.'),
    ('You are doing fine', 'Slow days happen. Open one topic whenever you like.'),
    ('A note from EXMIFY', 'Drink some water, take a breath, then try one question.'),
    ('Your place is saved', 'Your study plan will be right here whenever you want it.'),
    ('Rest counts too', 'Sleep helps memory settle. Be kind to yourself tonight.'),
    ('You have come this far', 'One chapter at a time is enough. We are glad you are here.'),
    ('Stuck on something?', 'You do not have to solve it alone. Ask a classmate in Community.'),
]


def send(sub, title, body, url='/study.html'):
    from pywebpush import WebPushException, webpush
    try:
        webpush({'endpoint': sub.endpoint, 'keys': {'p256dh': sub.p256dh, 'auth': sub.auth}},
                data=json.dumps({'title': title, 'body': body, 'url': url}),
                vapid_private_key=os.environ['VAPID_PRIVATE_KEY'],
                vapid_claims={'sub': 'https://exmify-fjf1.onrender.com'}, ttl=86400, timeout=10)
        return True
    except WebPushException as error:
        if error.response is not None and error.response.status_code in (404, 410):
            sub.delete()  # the device removed this subscription
        else:
            logging.getLogger('django.request').error('Push failed: %s', error)
    except Exception as error:  # one bad device must not stop the others
        logging.getLogger('django.request').error('Push failed: %s', error)
    return False


@api_view(['GET', 'POST'])
def push(request):
    """GET the public key, or POST this device's subscription and review dates."""
    key = os.getenv('VAPID_PUBLIC_KEY', '')
    if request.method == 'GET':
        return Response({'key': key})
    try:
        info = request.data['subscription']
        endpoint = str(info['endpoint'])
        p256dh, auth = str(info['keys']['p256dh']), str(info['keys']['auth'])
        dates = [date.fromisoformat(d).isoformat() for d in list(request.data.get('dates', []))[:200]]
    except (KeyError, TypeError, ValueError):
        return Response({'error': 'Bad subscription.'}, status=400)
    if not allowed(endpoint) or len(endpoint) > 700 or len(p256dh) > 200 or len(auth) > 100:
        return Response({'error': 'This browser is not supported.'}, status=400)
    sub, _ = PushSubscription.objects.update_or_create(
        endpoint=endpoint, defaults={'user': request.user, 'p256dh': p256dh, 'auth': auth, 'dates': dates})
    extra = PushSubscription.objects.filter(user=request.user).order_by('-id').values_list('id', flat=True)[10:]
    PushSubscription.objects.filter(id__in=list(extra)).delete()
    sent = bool(request.data.get('test')) and send(sub, 'Alerts are on', 'We are here with you. Expect at most one message a day.')
    return Response({'ok': True, 'test_sent': sent})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def push_send(request):
    """Called once a day by the GitHub Action."""
    secret = os.getenv('CRON_SECRET', '')
    given = request.headers.get('Authorization', '')
    if not secret or not os.getenv('VAPID_PRIVATE_KEY'):
        return Response({'error': 'Notifications are not set up.'}, status=503)
    if not compare_digest(given.encode(), f'Bearer {secret}'.encode()):
        return Response({'error': 'Not allowed.'}, status=403)
    today = timezone.localdate()
    count = 0
    for sub in PushSubscription.objects.exclude(last_sent=today).iterator():
        due = sum(d <= today.isoformat() for d in sub.dates)
        if due:
            sent = send(sub, 'Time to recall', f'{due} topic{"s" if due > 1 else ""} waiting. You can do this, one at a time.')
        else:
            sent = send(sub, *SWEET[(today.toordinal() + sub.pk) % len(SWEET)], url='/dashboard.html')
        if sent:
            PushSubscription.objects.filter(pk=sub.pk).update(last_sent=today)
            count += 1
    return Response({'sent': count})
