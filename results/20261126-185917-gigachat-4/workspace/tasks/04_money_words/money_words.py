#!/usr/bin/env python3
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


ONES_M = {
    0: "", 1: "один", 2: "два", 3: "три", 4: "четыре",
    5: "пять", 6: "шесть", 7: "семь", 8: "восемь", 9: "девять",
    10: "десять", 11: "одиннадцать", 12: "двенадцать", 13: "тринадцать",
    14: "четырнадцать", 15: "пятнадцать", 16: "шестнадцать", 17: "семнадцать",
    18: "восемнадцать", 19: "девятнадцать",
}
TENS = {
    2: "двадцать", 3: "тридцать", 4: "сорок", 5: "пятьдесят",
    6: "шестьдесят", 7: "семьдесят", 8: "восемьдесят", 9: "девяносто",
}
HUNDREDS = {
    1: "сто", 2: "двести", 3: "триста", 4: "четыреста",
    5: "пятьсот", 6: "шестьсот", 7: "семьсот", 8: "восемьсот", 9: "девятьсот",
}
ONES_F = {1: "одна", 2: "две"}


def _triad(n, gender):
    if n == 0:
        return ""
    h = n // 100
    t = (n // 10) % 10
    u = n % 10
    parts = []
    if h:
        parts.append(HUNDREDS[h])
    if t == 1:
        parts.append(ONES_M[n % 100])
    else:
        if t:
            parts.append(TENS[t])
        if u:
            if gender == "f" and u in (1, 2):
                parts.append(ONES_F[u])
            else:
                parts.append(ONES_M[u])
    return " ".join(parts)


def _plural(n, one, few, many):
    if 11 <= (n % 100) <= 14:
        return many
    r = n % 10
    if r == 1:
        return one
    if 2 <= r <= 4:
        return few
    return many


def _parse(amount):
    if isinstance(amount, bool):
        raise TypeError("bool is not allowed")
    if isinstance(amount, float):
        raise TypeError("float is not allowed")
    if isinstance(amount, int):
        d = Decimal(amount)
    elif isinstance(amount, Decimal):
        d = amount
    elif isinstance(amount, str):
        s = amount.strip().replace(" ", "").replace(",", ".")
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise ValueError("invalid amount string")
    else:
        raise TypeError("unsupported type")
    return d


def amount_in_words(amount):
    d = _parse(amount)
    if d < 0:
        raise ValueError("negative amount")
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d > Decimal("999999999999.99"):
        raise ValueError("amount out of range")

    kop = int((d * 100) % 100)
    rub = int(d)

    if rub == 0:
        words = "Ноль"
    else:
        parts = []
        billions = rub // 1_000_000_000
        millions = (rub // 1_000_000) % 1000
        thousands = (rub // 1_000) % 1000
        units = rub % 1000
        if billions:
            parts.append(_triad(billions, "m").capitalize())
            parts.append(_plural(billions, "миллиард", "миллиарда", "миллиардов"))
        if millions:
            parts.append(_triad(millions, "m").capitalize())
            parts.append(_plural(millions, "миллион", "миллиона", "миллионов"))
        if thousands:
            parts.append(_triad(thousands, "f").capitalize())
            parts.append(_plural(thousands, "тысяча", "тысячи", "тысяч"))
        if units:
            parts.append(_triad(units, "m").capitalize())
        words = " ".join(parts) if parts else "Ноль"

    rub_word = _plural(rub, "рубль", "рубля", "рублей")
    kop_word = _plural(kop, "копейка", "копейки", "копеек")
    return f"{words} {rub_word} {kop:02d} {kop_word}"
