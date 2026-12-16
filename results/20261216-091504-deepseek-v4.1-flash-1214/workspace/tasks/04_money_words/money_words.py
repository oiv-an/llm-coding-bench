import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("999999999999.99")

ONES_MASC = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
ONES_FEM = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
TEENS = [
    "десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
    "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать",
]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят",
        "семьдесят", "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот",
            "семьсот", "восемьсот", "девятьсот"]

SPACE_RE = re.compile(r"[\s\u00a0\u202f]")
NO_SPACE_RE = re.compile(r"^\d+(?:[.,]\d+)?$")
GROUPED_RE = re.compile(r"^\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?$")


def _plural(n, one, few, many):
    n = abs(n)
    if 11 <= n % 100 <= 14:
        return many
    last = n % 10
    if last == 1:
        return one
    if 2 <= last <= 4:
        return few
    return many


def _triple(n, feminine):
    parts = []
    h = n // 100
    rest = n % 100
    if h:
        parts.append(HUNDREDS[h])
    if 10 <= rest <= 19:
        parts.append(TEENS[rest - 10])
    else:
        t = rest // 10
        o = rest % 10
        if t:
            parts.append(TENS[t])
        if o:
            parts.append((ONES_FEM if feminine else ONES_MASC)[o])
    return " ".join(parts)


def _rubles_words(n):
    if n == 0:
        return "Ноль"
    groups = [
        (n // 1_000_000_000, "миллиард", "миллиарда", "миллиардов", False),
        ((n // 1_000_000) % 1000, "миллион", "миллиона", "миллионов", False),
        ((n // 1000) % 1000, "тысяча", "тысячи", "тысяч", True),
        (n % 1000, "", "", "", False),
    ]
    parts = []
    for value, one, few, many, feminine in groups:
        if value == 0:
            continue
        words = _triple(value, feminine)
        if one:
            words = words + " " + _plural(value, one, few, many)
        parts.append(words)
    result = " ".join(parts)
    return result[0].upper() + result[1:]


def _parse_str(value):
    s = value.strip()
    if not s:
        raise ValueError("empty amount")
    if s.startswith("-"):
        raise ValueError("negative amount")
    if not (NO_SPACE_RE.match(s) or GROUPED_RE.match(s)):
        raise ValueError("invalid amount: %r" % (value,))
    cleaned = SPACE_RE.sub("", s).replace(",", ".")
    try:
        dec = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError("invalid amount: %r" % (value,)) from exc
    if not dec.is_finite():
        raise ValueError("invalid amount: %r" % (value,))
    return dec


def _to_decimal(amount):
    if isinstance(amount, bool):
        raise TypeError("bool is not allowed")
    if isinstance(amount, float):
        raise TypeError("float is not allowed")
    if isinstance(amount, int):
        dec = Decimal(amount)
    elif isinstance(amount, Decimal):
        dec = amount
    elif isinstance(amount, str):
        dec = _parse_str(amount)
    else:
        raise TypeError("unsupported amount type: %s" % type(amount).__name__)
    if not dec.is_finite():
        raise ValueError("non-finite amount")
    if dec < 0:
        raise ValueError("negative amount")
    return dec


def amount_in_words(amount) -> str:
    dec = _to_decimal(amount)
    if dec > MAX_AMOUNT + Decimal("0.01"):
        raise ValueError("amount out of range")
    try:
        rounded = dec.quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError("amount out of range") from exc
    if rounded > MAX_AMOUNT:
        raise ValueError("amount out of range")
    total_cents = int(rounded * 100)
    rubles = total_cents // 100
    kopecks = total_cents % 100
    rub_words = _rubles_words(rubles)
    rub_unit = _plural(rubles, "рубль", "рубля", "рублей")
    kop_unit = _plural(kopecks, "копейка", "копейки", "копеек")
    return f"{rub_words} {rub_unit} {kopecks:02d} {kop_unit}"
