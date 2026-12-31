"""Real diagrams and photos from Wikimedia Commons: free to use, with credit."""
import html
import json
import logging
import re
import urllib.parse
import urllib.request

API = 'https://commons.wikimedia.org/w/api.php'
FILES = 'https://upload.wikimedia.org/'
AGENT = {'User-Agent': 'EXMIFY/1.0 (https://exmify-fjf1.onrender.com; study site)'}
# Students are young: skip anything that is not clearly school material.
BLOCKED = re.compile(r'nude|naked|nudity|sex|porn|erotic|penis|vagina|vulva|breast|genital|corpse|cadaver|'
                     r'gore|execution|suicide|self.harm|weapon', re.I)


def _get(url, limit):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=10) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('file too large')
    return data


def _plain(value):
    return html.unescape(re.sub(r'<[^>]+>', '', str(value))).strip()


def find(term):
    """{'url', 'page', 'credit'} for a diagram of the term, or None."""
    term = ' '.join(re.sub(r'[^A-Za-z0-9 -]', ' ', term).split())[:60]
    if not term or BLOCKED.search(term):
        return None
    query = urllib.parse.urlencode({
        'action': 'query', 'format': 'json', 'generator': 'search', 'gsrnamespace': 6, 'gsrlimit': 8,
        'gsrsearch': f'{term} diagram filetype:bitmap|drawing', 'prop': 'imageinfo',
        'iiprop': 'url|extmetadata', 'iiurlwidth': 640})
    try:
        pages = json.loads(_get(f'{API}?{query}', 2_000_000))['query']['pages'].values()
        for page in sorted(pages, key=lambda p: p.get('index', 99)):
            info = (page.get('imageinfo') or [{}])[0]
            meta = info.get('extmetadata') or {}
            words = [page.get('title', '')] + [_plain(meta.get(k, {}).get('value', ''))
                                               for k in ('Categories', 'ImageDescription')]
            url = info.get('thumburl', '')
            if not url.startswith(FILES) or BLOCKED.search(' '.join(words)):
                continue
            author = _plain(meta.get('Artist', {}).get('value', ''))[:60] or 'Unknown author'
            licence = _plain(meta.get('LicenseShortName', {}).get('value', ''))[:30]
            return {'url': url, 'page': info.get('descriptionurl', ''),
                    'credit': ' · '.join(x for x in (author, licence, 'Wikimedia Commons') if x)}
    except Exception as error:  # no picture is better than a broken reply
        logging.getLogger('django.request').error('Picture search failed: %s', error)
    return None


def download(url):
    if not url.startswith(FILES):
        return None
    try:
        return _get(url, 5_000_000)
    except Exception as error:
        logging.getLogger('django.request').error('Picture download failed: %s', error)
        return None
