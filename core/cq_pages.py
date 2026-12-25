"""CQ pages as SVG images: the browser draws the Bangla, so the server needs no fonts."""
import html
import math
import re


def svg_page(blocks):
    lines = sum(math.ceil(len(part) / 48) or 1 for block in blocks for part in block.split('\n'))
    height = 60 + lines * 34 + len(blocks) * 14
    body = ''.join(f'<p style="white-space:pre-wrap;margin:0 0 14px">{html.escape(b)}</p>' for b in blocks)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{height}">'
            '<rect width="100%" height="100%" fill="#fff"/>'
            f'<foreignObject x="30" y="30" width="740" height="{height - 40}">'
            '<div xmlns="http://www.w3.org/1999/xhtml" style="font:19px/1.7 serif;color:#000">'
            f'{body}</div></foreignObject></svg>').encode()


def is_svg(data):
    return data.startswith(b'<svg')


def page_text(data):
    return html.unescape(re.sub(r'<[^>]+>', '\n', data.decode())).strip()
