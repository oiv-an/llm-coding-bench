#!/usr/bin/env python3
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


_ONES = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
_TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
          "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
_TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят",
         "семьдесят", "восемьдесят", "девяносто"]
_HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот",
             "семьсот", "восемьсот", "девятьсот"]

_FEM_ONES = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]

_THOUSANDS = ["тысяча", "тысячи", "тысяч"]
_MILLIONS = ["миллион", "миллиона", "миллионов"]
_BILLIONS = ["миллиард", "миллиарда", "миллиардов"]


def _plural(n: int, forms: list) -> str:
    if 11 <= n % 100 <= 14:
        return forms[2]
    r = n % 10
    if r == 1:
        return forms[0]
    if 2 <= r <= 4:
        return forms[1]
    return forms[2]


def _triad(n: int, fem: bool = False) -> str:
    if n == 0:
        return ""
    h = n // 100
    t = (n // 10) % 10
    u = n % 10
    parts = []
    if h:
        parts.append(_HUNDREDS[h])
    if t == 1:
        parts.append(_TEENS[u])
    else:
        if t:
            parts.append(_TENS[t])
        if u:
            parts.append((_FEM_ONES if fem else _ONES)[u])
    return " ".join(parts)


def _to_words(n: int) -> str:
    if n == 0:
        return "ноль"
    billions = n // 1_000_000_000
    millions = (n // 1_000_000) % 1000
    thousands = (n // 1_000) % 1000
    rest = n % 1000
    parts = []
    if billions:
        parts.append(_triad(billions) + " " + _plural(billions, _BILLIONS))
    if millions:
        parts.append(_triad(millions) + " " + _plural(millions, _MILLIONS))
    if thousands:
        parts.append(_triad(thousands, fem=True) + " " + _plural(thousands, _THOUSANDS))
    if rest:
        parts.append(_triad(rest))
    return " ".join(parts).strip()


def amount_in_words(amount) -> str:
    if isinstance(amount, bool):
        raise TypeError("bool is not allowed")
    if isinstance(amount, float):
        raise TypeError("float is not allowed")

    if isinstance(amount, int):
        d = Decimal(amount)
    elif isinstance(amount, Decimal):
        d = amount
    elif isinstance(amount, str):
        s = amount.strip().replace(" ", "").replace("\u00a0", "").replace(",", ".")
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise ValueError("not a number")
    else:
        raise TypeError("unsupported type")

    if d < 0:
        raise ValueError("negative amount")
    if d > Decimal("999999999999.99"):
        raise ValueError("out of range")

    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d > Decimal("999999999999.99"):
        raise ValueError("out of range after rounding")

    rubles = int(d // 1)
    kopeks = int((d % 1) * 100)

    words = _to_words(rubles)
    words = words[0].upper() + words[1:] if words else words
    ruble_form = _plural(rubles, ["рубль", "рубля", "рублей"])
    kopek_form = _plural(kopeks, ["копейка", "копейки", "копеек"])

    return f"{words} {ruble_form} {kopeks:02d} {kopek_form}"
