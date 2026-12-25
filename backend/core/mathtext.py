"""Repair LaTeX in AI replies. The browser draws it (js/math.js)."""
import re


def clean(text):
    # JSON can read "\times", "\frac", "\neq" as a control character plus the rest of the word.
    for bad, letter in (('\t', 't'), ('\f', 'f'), ('\b', 'b'), ('\r', 'r')):
        text = re.sub(bad + r'(?=[a-z])', lambda _: '\\' + letter, text)
    return re.sub(r'\n(?=(?:abla|eq|u)\b)', lambda _: '\\n', text)
