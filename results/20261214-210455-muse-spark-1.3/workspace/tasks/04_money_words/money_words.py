"""Task 04: amount in words (rubles/kopecks)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_ONES_M = [
    "", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять",
]
_TEENS_M = [
    "", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать",
    "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать",
]
_TENS_M = [
    "", "десять", "двадцать", "тридцать", "сорок", "пятьдесят",
    "шестьдесят", "семьдесят", "восемьдесят", "девяносто",
]
_HUNDREDS_M = [
    "", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот",
    "семьсот", "восемьсот", "девятьсот",
]

_ONES_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]


def _hundreds(n, f_form=False):
    """0..999 words; f_form selects feminine one/two."""
    ones = _ONES_F if f_form else _ONES_M
    out = []
    h = n // 100
    r = n % 100
    if h:
        out.append(_HUNDREDS_M[h])
    if 10 < r < 20:
        out.append(_TEENS_M[r - 10])
    else:
        t = r // 10
        u = r % 10
        if t:
            out.append(_TENS_M[t])
        if u:
            out.append(ones[u])
    return " ".join(out)


def _rub_word(n):
    n = abs(n) % 100
    if 10 < n < 20:
        return "рублей"
    u = n % 10
    if u == 1:
        return "рубль"
    if u in (2, 3, 4):
        return "рубля"
    return "рублей"


def _kop_word(n):
    n = abs(n) % 100
    if 10 < n < 20:
        return "копеек"
    u = n % 10
    if u == 1:
        return "копейка"
    if u in (2, 3, 4):
        return "копейки"
    return "копеек"


def amount_in_words(amount):
    if isinstance(amount, bool):
        raise TypeError("bool is not accepted")
    if isinstance(amount, float):
        raise TypeError("float is not accepted")
    if isinstance(amount, int):
        d = Decimal(amount)
    elif isinstance(amount, Decimal):
        d = amount
    elif isinstance(amount, str):
        s = amount.strip()
        s = s.replace(" ", "").replace(",", ".")
        if not re.fullmatch(r"-?\d+(\.\d+)?", s):
            raise ValueError("not a number")
        d = Decimal(s)
    else:
        raise ValueError("not a number")

    if d < 0:
        raise ValueError("negative amount")
    if d > Decimal("999999999999.99"):
        raise ValueError("amount out of range")

    q = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if q > Decimal("999999999999.99"):
        raise ValueError("amount out of range after rounding")

    rubles = int(q)
    kopeks = int((q - rubles) * 100)

    if rubles == 0:
        rub_words = "Ноль"
    else:
        out = []
        groups = [
            (rubles // 1_000_000_000, False, "миллиард", "миллиарда", "миллиардов"),
            (rubles // 1_000_000 % 1000, False, "миллион", "миллиона", "миллионов"),
            (rubles // 1_000 % 1000, True, "тысяча", "тысячи", "тысяч"),
            (rubles % 1000, False, "", "", ""),
        ]
        first = True
        for val, f_form, one, few, many in groups:
            if val == 0:
                continue
            w = _hundreds(val, f_form=f_form)
            m = val % 100
            if 10 < m < 20:
                unit = many
            else:
                u = val % 10
                if u == 1:
                    unit = one
                elif u in (2, 3, 4):
                    unit = few
                else:
                    unit = many
            piece = (w + " " + unit).strip()
            if first:
                piece = piece[:1].upper() + piece[1:]
                first = False
            out.append(piece)
        rub_words = " ".join(out)

    result = f"{rub_words} {_rub_word(rubles)} {kopeks:02d} {_kop_word(kopeks)}"
    return result
