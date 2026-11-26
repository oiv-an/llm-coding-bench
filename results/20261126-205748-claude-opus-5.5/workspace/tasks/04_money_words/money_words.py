"""Russian amount-in-words for payment documents."""
import re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

MAX_AMOUNT = Decimal("999999999999.99")

_UNITS_M = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
_UNITS_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
_TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
          "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
_TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят",
         "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
_HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот",
             "шестьсот", "семьсот", "восемьсот", "девятьсот"]

# (forms, feminine)
_SCALES = [
    (("миллиард", "миллиарда", "миллиардов"), False),
    (("миллион", "миллиона", "миллионов"), False),
    (("тысяча", "тысячи", "тысяч"), True),
]

_NUM_RE = re.compile(r"^[+-]?(?:\d+(?:[ \u00a0\u202f]+\d+)*)?(?:[.,]\d*)?$")


def _plural(n: int, forms) -> str:
    n100 = n % 100
    n10 = n % 10
    if 11 <= n100 <= 14:
        return forms[2]
    if n10 == 1:
        return forms[0]
    if 2 <= n10 <= 4:
        return forms[1]
    return forms[2]


def _triad(n: int, feminine: bool) -> list:
    words = []
    h, rest = divmod(n, 100)
    if h:
        words.append(_HUNDREDS[h])
    if 10 <= rest <= 19:
        words.append(_TEENS[rest - 10])
    else:
        t, u = divmod(rest, 10)
        if t:
            words.append(_TENS[t])
        if u:
            words.append((_UNITS_F if feminine else _UNITS_M)[u])
    return words


def _to_decimal(amount) -> Decimal:
    if isinstance(amount, bool) or isinstance(amount, float):
        raise TypeError("float/bool amounts are not accepted")
    if isinstance(amount, int):
        return Decimal(amount)
    if isinstance(amount, Decimal):
        if not amount.is_finite():
            raise ValueError("amount must be a finite number")
        return amount
    if isinstance(amount, str):
        s = amount.strip()
        if not s or not _NUM_RE.match(s) or not any(c.isdigit() for c in s):
            raise ValueError(f"not a number: {amount!r}")
        s = re.sub(r"[ \u00a0\u202f]+", "", s).replace(",", ".")
        try:
            return Decimal(s)
        except InvalidOperation:
            raise ValueError(f"not a number: {amount!r}")
    raise TypeError(f"unsupported amount type: {type(amount).__name__}")


def amount_in_words(amount) -> str:
    value = _to_decimal(amount)
    if value < 0:
        raise ValueError("negative amount")
    value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if value > MAX_AMOUNT:
        raise ValueError("amount out of range")

    cents_total = int(value * 100)
    rubles, kop = divmod(cents_total, 100)

    words = []
    if rubles == 0:
        words.append("ноль")
    else:
        billions, r = divmod(rubles, 10 ** 9)
        millions, r = divmod(r, 10 ** 6)
        thousands, units = divmod(r, 1000)
        for part, (forms, fem) in zip((billions, millions, thousands), _SCALES):
            if part:
                words.extend(_triad(part, fem))
                words.append(_plural(part, forms))
        if units:
            words.extend(_triad(units, False))

    text = " ".join(words)
    text = text[0].upper() + text[1:]
    rub_word = _plural(rubles, ("рубль", "рубля", "рублей"))
    kop_word = _plural(kop, ("копейка", "копейки", "копеек"))
    return f"{text} {rub_word} {kop:02d} {kop_word}"
