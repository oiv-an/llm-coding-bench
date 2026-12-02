#!/usr/bin/env python3
"""Render a money amount in Russian words (rubles and kopecks)."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MAX_AMOUNT = Decimal("999999999999.99")
CENT = Decimal("0.01")

_ONES_M = [
    "", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять",
]
_ONES_F = [
    "", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять",
]
_TEENS = [
    "десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
    "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать",
]
_TENS = [
    "", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят",
    "семьдесят", "восемьдесят", "девяносто",
]
_HUNDREDS = [
    "", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот",
    "семьсот", "восемьсот", "девятьсот",
]


def _plural(n: int, one: str, few: str, many: str) -> str:
    n = abs(n) % 100
    if 11 <= n <= 19:
        return many
    n %= 10
    if n == 1:
        return one
    if 2 <= n <= 4:
        return few
    return many


def _triad_words(n: int, female: bool) -> list:
    words = []
    hundreds, rest = divmod(n, 100)
    if hundreds:
        words.append(_HUNDREDS[hundreds])
    if 10 <= rest <= 19:
        words.append(_TEENS[rest - 10])
    else:
        tens, ones = divmod(rest, 10)
        if tens:
            words.append(_TENS[tens])
        if ones:
            words.append((_ONES_F if female else _ONES_M)[ones])
    return words


def _amount_to_decimal(amount) -> Decimal:
    if isinstance(amount, bool):
        raise TypeError("bool is not accepted as money amount")
    if isinstance(amount, float):
        raise TypeError("float is not accepted as money amount")
    if isinstance(amount, int):
        value = Decimal(amount)
    elif isinstance(amount, Decimal):
        value = amount
    elif isinstance(amount, str):
        cleaned = re.sub(r"\s+", "", amount).replace(",", ".")
        if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", cleaned):
            raise ValueError(f"not a number: {amount!r}")
        try:
            value = Decimal(cleaned)
        except InvalidOperation:
            raise ValueError(f"not a number: {amount!r}") from None
    else:
        raise TypeError(f"unsupported type: {type(amount).__name__}")

    if not value.is_finite():
        raise ValueError("amount must be finite")
    if value < 0:
        raise ValueError("negative amounts are not supported")
    value = value.quantize(CENT, rounding=ROUND_HALF_UP)
    if value > MAX_AMOUNT:
        raise ValueError("amount is out of supported range")
    return value


def amount_in_words(amount) -> str:
    value = _amount_to_decimal(amount)
    rubles = int(value)
    kopecks = int((value - rubles) * 100)

    if rubles == 0:
        rub_words = ["ноль"]
    else:
        rub_words = []
        billions, rest = divmod(rubles, 1_000_000_000)
        millions, rest = divmod(rest, 1_000_000)
        thousands, ones = divmod(rest, 1_000)
        if billions:
            rub_words += _triad_words(billions, female=False)
            rub_words.append(_plural(billions, "миллиард", "миллиарда", "миллиардов"))
        if millions:
            rub_words += _triad_words(millions, female=False)
            rub_words.append(_plural(millions, "миллион", "миллиона", "миллионов"))
        if thousands:
            rub_words += _triad_words(thousands, female=True)
            rub_words.append(_plural(thousands, "тысяча", "тысячи", "тысяч"))
        if ones:
            rub_words += _triad_words(ones, female=False)

    rub_line = " ".join(rub_words)
    rub_line = rub_line[:1].upper() + rub_line[1:]
    rub_unit = _plural(rubles, "рубль", "рубля", "рублей")
    kop_unit = _plural(kopecks, "копейка", "копейки", "копеек")
    return f"{rub_line} {rub_unit} {kopecks:02d} {kop_unit}"