"""Turn LaTeX-style maths in AI replies into ordinary characters that show on any phone."""
import re

SYMBOLS = {
    'times': '×', 'cdot': '·', 'div': '÷', 'pm': '±', 'leq': '≤', 'le': '≤', 'geq': '≥', 'ge': '≥',
    'neq': '≠', 'approx': '≈', 'propto': '∝', 'infty': '∞', 'rightarrow': '→', 'to': '→',
    'degree': '°', 'circ': '°', 'angle': '∠', 'int': '∫', 'sum': 'Σ', 'partial': '∂', 'nabla': '∇',
    'alpha': 'α', 'beta': 'β', 'gamma': 'γ', 'delta': 'δ', 'Delta': 'Δ', 'theta': 'θ', 'lambda': 'λ',
    'mu': 'μ', 'pi': 'π', 'rho': 'ρ', 'sigma': 'σ', 'tau': 'τ', 'phi': 'φ', 'omega': 'ω', 'Omega': 'Ω',
    'sin': 'sin', 'cos': 'cos', 'tan': 'tan', 'cot': 'cot', 'log': 'log', 'ln': 'ln', 'lim': 'lim',
}
UP = str.maketrans('0123456789+-n', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ')
DOWN = str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')


def clean(text):
    # JSON reads "\times", "\frac" and similar as a control character plus the rest of the word.
    for bad, letter in (('\t', 't'), ('\f', 'f'), ('\b', 'b'), ('\r', 'r')):
        text = re.sub(bad + r'(?=[a-z])', lambda _: '\\' + letter, text)
    if not re.search(r'[\\$^_]', text):
        return text
    text = re.sub(r'\$+|\\[()\[\]]|\\(?:left|right)(?![a-z])', '', text)
    text = re.sub(r'\\(?:text|mathrm|mathbf|vec|hat|overrightarrow)\s*\{([^{}]*)\}', r'\1', text)
    for _ in range(3):  # inner brackets first
        text = re.sub(r'\\sqrt\s*\{([^{}]*)\}', r'√(\1)', text)
        text = re.sub(r'\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'(\1)/(\2)', text)
    text = re.sub(r'\^\s*\{?\\circ\}?', '°', text)
    text = re.sub(r'\\([A-Za-z]+)', lambda m: SYMBOLS.get(m[1], m[0]), text)
    text = re.sub(r'\^\{([0-9n+-]+)\}|\^(-?[0-9n])', lambda m: (m[1] or m[2]).translate(UP), text)
    return re.sub(r'_\{([0-9]+)\}|_([0-9])', lambda m: (m[1] or m[2]).translate(DOWN), text)
