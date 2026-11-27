#!/usr/bin/env python3
"""Render a non-negative monetary amount in Russian words."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ONES_M = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
ONES_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот"]


def _plural(n, forms):
    last_two = n % 100
    if 11 <= last_two <= 14:
        return forms[2]
    last = n % 10
    return forms[0] if last == 1 else forms[1] if 2 <= last <= 4 else forms[2]


def _triplet(n, feminine=False):
    words = []
    hundreds, rem = divmod(n, 100)
    tens, ones = divmod(rem, 10)
    if hundreds:
        words.append(HUNDREDS[hundreds])
    if tens == 1:
        words.append(TEENS[ones])
    else:
        if tens:
            words.append(TENS[tens])
        if ones:
            words.append((ONES_F if feminine else ONES_M)[ones])
    return words


def _integer_words(number):
    if number == 0:
        return "ноль"
    groups = []
    scales = [
        ("", "", ""),
        ("тысяча", "тысячи", "тысяч"),
        ("миллион", "миллиона", "миллионов"),
        ("миллиард", "миллиарда", "миллиардов"),
    ]
    group_index = 0
    while number:
        number, chunk = divmod(number, 1000)
        if chunk:
            words = _triplet(chunk, feminine=(group_index == 1))
            if group_index:
                words.append(_plural(chunk, scales[group_index]))
            groups.append(" ".join(words))
        group_index += 1
    return " ".join(reversed(groups))


def amount_in_words(amount) -> str:
    if isinstance(amount, (float, bool)):
        raise TypeError("float and bool are not accepted")
    if not isinstance(amount, (int, Decimal, str)):
        raise TypeError("amount must be int, Decimal, or str")
    try:
        if isinstance(amount, str):
            value = Decimal("".join(amount.strip().split()).replace(",", "."))
        else:
            value = Decimal(amount)
        if not value.is_finite() or value < 0:
            raise ValueError("amount must be finite and non-negative")
        value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:
        if isinstance(exc, ValueError) and str(exc) == "amount must be finite and non-negative":
            raise
        raise ValueError("invalid amount") from exc

    kopecks_total = int(value * 100)
    rubles, kopecks = divmod(kopecks_total, 100)
    if rubles > 999_999_999_999:
        raise ValueError("amount is out of range")
    words = _integer_words(rubles)
    words = words[0].upper() + words[1:]
    ruble_word = _plural(rubles, ("рубль", "рубля", "рублей"))
    kopeck_word = _plural(kopecks, ("копейка", "копейки", "копеек"))
    return f"{words} {ruble_word} {kopecks:02d} {kopeck_word}"
