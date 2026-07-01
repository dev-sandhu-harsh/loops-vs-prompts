import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction

_FRACTION = re.compile(r"-?\d+\s*/\s*\d+")
_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
_ANSWER_LINE = re.compile(r"answer\s*[:=]\s*(.*)", re.IGNORECASE)


@dataclass
class CheckResult:
    correct: bool
    parsed: str        # canonical string form of the parsed prediction, or ""
    parse_failed: bool


def _to_fraction(token):
    token = token.strip().strip(".").replace("$", "").replace(",", "").replace("%", "").strip()
    if not token:
        return None
    try:
        if "/" in token:
            num, den = token.split("/")
            return Fraction(Decimal(num.strip())) / Fraction(Decimal(den.strip()))
        return Fraction(Decimal(token))
    except (InvalidOperation, ZeroDivisionError, ValueError):
        return None


def _first_number(segment):
    m = _FRACTION.search(segment)
    if m:
        return m.group(0)
    m = _NUMBER.search(segment)
    return m.group(0) if m else None


def extract_pred(text):
    """Take the number from the last 'Answer:' line; otherwise the last number in the text."""
    answer_tokens = [m.group(1) for m in _ANSWER_LINE.finditer(text)]
    if answer_tokens:
        token = _first_number(answer_tokens[-1])
        if token is not None:
            return _to_fraction(token)
    nums = _NUMBER.findall(text)
    if nums:
        return _to_fraction(nums[-1])
    return None


def parse_gold(gold):
    return _to_fraction(str(gold))


def check(pred_text, gold):
    gold_value = parse_gold(gold)
    pred_value = extract_pred(pred_text)
    if pred_value is None:
        return CheckResult(False, "", True)
    return CheckResult(pred_value == gold_value, _canon(pred_value), False)


def _canon(frac):
    if frac.denominator == 1:
        return str(frac.numerator)
    return f"{frac.numerator}/{frac.denominator}"
