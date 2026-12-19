import re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

MAX_TOTAL = Decimal("999999999999.99")

ONES_M = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
ONES_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
         "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят",
        "семьдесят", "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот",
            "семьсот", "восемьсот", "девятьсот"]


def _plural(n, forms):
    # forms: (singular, paucal, plural)
    if 11 <= n % 100 <= 14:
        return forms[2]
    if n % 10 == 1:
        return forms[0]
    if 2 <= n % 10 <= 4:
        return forms[1]
    return forms[2]


def _triple(n, feminine):
    parts = []
    h, rem = divmod(n, 100)
    if h:
        parts.append(HUNDREDS[h])
    if 10 <= rem <= 19:
        parts.append(TEENS[rem - 10])
    else:
        t, o = divmod(rem, 10)
        if t:
            parts.append(TENS[t])
        if o:
            parts.append((ONES_F if feminine else ONES_M)[o])
    return parts


def _rubles_word(n):
    if n == 0:
        return "Ноль рублей"
    groups = []  # (value, feminine, scale_forms)
    billions, rest = divmod(n, 10**9)
    millions, rest = divmod(rest, 10**6)
    thousands, rest = divmod(rest, 10**3)
    if billions:
        groups.append((billions, False, ("миллиард", "миллиарда", "миллиардов")))
    if millions:
        groups.append((millions, False, ("миллион", "миллиона", "миллионов")))
    if thousands:
        groups.append((thousands, True, ("тысяча", "тысячи", "тысяч")))
    groups.append((rest, False, ("рубль", "рубля", "рублей")))
    parts = []
    for val, fem, forms in groups:
        parts.extend(_triple(val, fem))
        parts.append(_plural(val, forms))
    return " ".join(parts).capitalize()


def _parse(amount):
    if isinstance(amount, bool) or isinstance(amount, float):
        raise TypeError("float/bool not accepted")
    if isinstance(amount, int):
        d = Decimal(amount)
    elif isinstance(amount, Decimal):
        d = amount
    elif isinstance(amount, str):
        s = amount.strip()
        if not s:
            raise ValueError("empty string")
        # spaces between groups, comma instead of dot
        s_clean = re.sub(r"\s+", "", s).replace(",", ".")
        # Validate: digits with at most one dot, at least one digit
        if not re.fullmatch(r"\d+(?:\.\d*)?|\.\d+", s_clean):
            raise ValueError(f"not a number: {amount!r}")
        try:
            d = Decimal(s_clean)
        except InvalidOperation:
            raise ValueError(f"not a number: {amount!r}") from None
    else:
        raise TypeError(f"unsupported type: {type(amount).__name__}")
    if not d.is_finite():
        raise ValueError("not finite")
    if d < 0:
        raise ValueError("negative amount")
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d > MAX_TOTAL:
        raise ValueError("amount out of range")
    return d


def amount_in_words(amount) -> str:
    d = _parse(amount)
    rubles = int(d)
    kopecks = int((d - rubles) * 100)
    return f"{_rubles_word(rubles)} {kopecks:02d} {_plural(kopecks, ('копейка', 'копейки', 'копеек'))}"
