from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Union

MAX_AMOUNT = Decimal("999999999999.99")
CENT = Decimal("0.01")

_STR_NUM_RE = re.compile(
    r"^[+-]?(?:\d(?:[\d \u00a0\u202f]*\d)?(?:[.,]\d*)?|[.,]\d+)$"
)

_UNITS_M = (
    "",
    "один",
    "два",
    "три",
    "четыре",
    "пять",
    "шесть",
    "семь",
    "восемь",
    "девять",
)

_UNITS_F = (
    "",
    "одна",
    "две",
    "три",
    "четыре",
    "пять",
    "шесть",
    "семь",
    "восемь",
    "девять",
)

_TEENS = (
    "десять",
    "одиннадцать",
    "двенадцать",
    "тринадцать",
    "четырнадцать",
    "пятнадцать",
    "шестнадцать",
    "семнадцать",
    "восемнадцать",
    "девятнадцать",
)

_TENS = (
    "",
    "",
    "двадцать",
    "тридцать",
    "сорок",
    "пятьдесят",
    "шестьдесят",
    "семьдесят",
    "восемьдесят",
    "девяносто",
)

_HUNDREDS = (
    "",
    "сто",
    "двести",
    "триста",
    "четыреста",
    "пятьсот",
    "шестьсот",
    "семьсот",
    "восемьсот",
    "девятьсот",
)

_SCALES = (
    (10**9, False, ("миллиард", "миллиарда", "миллиардов")),
    (10**6, False, ("миллион", "миллиона", "миллионов")),
    (10**3, True, ("тысяча", "тысячи", "тысяч")),
    (1, False, None),
)


def _plural(n: int, forms: tuple[str, str, str]) -> str:
    n100 = n % 100
    if 11 <= n100 <= 19:
        return forms[2]
    n10 = n % 10
    if n10 == 1:
        return forms[0]
    if 2 <= n10 <= 4:
        return forms[1]
    return forms[2]


def _triplet_to_words(n: int, feminine: bool) -> list[str]:
    words: list[str] = []
    h = n // 100
    rem = n % 100
    if h:
        words.append(_HUNDREDS[h])
    if 10 <= rem <= 19:
        words.append(_TEENS[rem - 10])
    else:
        t = rem // 10
        u = rem % 10
        if t:
            words.append(_TENS[t])
        if u:
            words.append((_UNITS_F if feminine else _UNITS_M)[u])
    return words


def _parse_amount(amount: Union[int, Decimal, str]) -> Decimal:
    if isinstance(amount, bool) or isinstance(amount, float):
        raise TypeError(f"Unsupported amount type: {type(amount).__name__}")
    if isinstance(amount, int):
        dec = Decimal(amount)
    elif isinstance(amount, Decimal):
        dec = amount
    elif isinstance(amount, str):
        s = amount.strip()
        if not s or not _STR_NUM_RE.match(s):
            raise ValueError(f"Invalid amount string: {amount!r}")
        cleaned = (
            s.replace(" ", "")
            .replace("\u00a0", "")
            .replace("\u202f", "")
            .replace(",", ".")
        )
        try:
            dec = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid amount string: {amount!r}") from exc
    else:
        raise TypeError(f"Unsupported amount type: {type(amount).__name__}")

    if not dec.is_finite():
        raise ValueError("Amount must be a finite number")
    if dec < 0:
        raise ValueError("Amount must not be negative")

    rounded = dec.quantize(CENT, rounding=ROUND_HALF_UP)
    if rounded > MAX_AMOUNT:
        raise ValueError("Amount exceeds maximum supported value")
    return rounded


def amount_in_words(amount: Union[int, Decimal, str]) -> str:
    rounded = _parse_amount(amount)
    total_kopecks = int(rounded * 100)
    rubles, kopecks = divmod(total_kopecks, 100)

    if rubles == 0:
        ruble_words = ["ноль"]
    else:
        ruble_words = []
        rem = rubles
        for divisor, feminine, scale_forms in _SCALES:
            triplet, rem = divmod(rem, divisor)
            if triplet == 0:
                continue
            ruble_words.extend(_triplet_to_words(triplet, feminine))
            if scale_forms is not None:
                ruble_words.append(_plural(triplet, scale_forms))

    ruble_words[0] = ruble_words[0][0].upper() + ruble_words[0][1:]
    ruble_unit = _plural(rubles, ("рубль", "рубля", "рублей"))
    kop_unit = _plural(kopecks, ("копейка", "копейки", "копеек"))
    return f"{' '.join(ruble_words)} {ruble_unit} {kopecks:02d} {kop_unit}"
