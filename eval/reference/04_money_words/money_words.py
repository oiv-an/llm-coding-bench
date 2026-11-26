from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
import re

ONES_M = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
ONES_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать",
         "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят",
        "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот",
            "восемьсот", "девятьсот"]
MAX = Decimal("999999999999.99")


def plural(n, forms):
    n = n % 100
    if 11 <= n <= 19:
        return forms[2]
    n %= 10
    if n == 1:
        return forms[0]
    if 2 <= n <= 4:
        return forms[1]
    return forms[2]


def triple(n, fem):
    out = []
    h, r = divmod(n, 100)
    if h:
        out.append(HUNDREDS[h])
    if 10 <= r <= 19:
        out.append(TEENS[r - 10])
    else:
        t, o = divmod(r, 10)
        if t:
            out.append(TENS[t])
        if o:
            out.append((ONES_F if fem else ONES_M)[o])
    return out


def rubles_words(n):
    if n == 0:
        return ["ноль"]
    words = []
    scales = [
        (10 ** 9, False, ("миллиард", "миллиарда", "миллиардов")),
        (10 ** 6, False, ("миллион", "миллиона", "миллионов")),
        (10 ** 3, True, ("тысяча", "тысячи", "тысяч")),
    ]
    for div, fem, forms in scales:
        q, n = divmod(n, div)
        if q:
            words += triple(q, fem) + [plural(q, forms)]
    words += triple(n, False)
    return words


def _parse(amount):
    if isinstance(amount, bool) or isinstance(amount, float):
        raise TypeError("unsupported type")
    if isinstance(amount, int):
        return Decimal(amount)
    if isinstance(amount, Decimal):
        if not amount.is_finite():
            raise ValueError("bad amount")
        return amount
    if isinstance(amount, str):
        s = amount.strip().replace("\u00a0", " ")
        if not re.fullmatch(r"\d{1,3}( \d{3})+([.,]\d+)?|\d+([.,]\d+)?", s):
            raise ValueError("bad amount")
        s = s.replace(" ", "").replace(",", ".")
        try:
            return Decimal(s)
        except InvalidOperation:
            raise ValueError("bad amount")
    raise TypeError("unsupported type")


def amount_in_words(amount):
    d = _parse(amount)
    if d < 0:
        raise ValueError("negative")
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d > MAX:
        raise ValueError("too big")
    cents = int(d * 100)
    rub, kop = divmod(cents, 100)
    words = rubles_words(rub)
    text = " ".join(words)
    text = text[0].upper() + text[1:]
    return (f"{text} {plural(rub, ('рубль', 'рубля', 'рублей'))} "
            f"{kop:02d} {plural(kop, ('копейка', 'копейки', 'копеек'))}")
