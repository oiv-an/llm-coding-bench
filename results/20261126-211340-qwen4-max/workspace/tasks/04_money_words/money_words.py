"""Task 04: amount in Russian words for payment orders (stdlib only)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MAX_AMOUNT = Decimal("999999999999.99")

ONES_M = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
ONES_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
TEENS = [
    "десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
    "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать",
]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят",
        "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот",
            "шестьсот", "семьсот", "восемьсот", "девятьсот"]

# (one, few, many, feminine)
RUB = ("рубль", "рубля", "рублей", False)
GROUPS = [
    RUB,
    ("тысяча", "тысячи", "тысяч", True),
    ("миллион", "миллиона", "миллионов", False),
    ("миллиард", "миллиарда", "миллиардов", False),
]
KOP = ("копейка", "копейки", "копеек")


def _plural(n, forms):
    n = abs(n) % 100
    if 11 <= n <= 14:
        return forms[2]
    n %= 10
    if n == 1:
        return forms[0]
    if 2 <= n <= 4:
        return forms[1]
    return forms[2]


def _triplet(n, feminine):
    words = []
    h = n // 100
    if h:
        words.append(HUNDREDS[h])
    rest = n % 100
    if 10 <= rest <= 19:
        words.append(TEENS[rest - 10])
    else:
        t = rest // 10
        if t:
            words.append(TENS[t])
        o = rest % 10
        if o:
            words.append((ONES_F if feminine else ONES_M)[o])
    return words


def amount_in_words(amount) -> str:
    if isinstance(amount, bool) or isinstance(amount, float):
        raise TypeError("float and bool are not accepted for money")
    if isinstance(amount, int):
        value = Decimal(amount)
    elif isinstance(amount, Decimal):
        value = amount
    elif isinstance(amount, str):
        cleaned = amount.replace(" ", "").replace(",", ".")
        try:
            value = Decimal(cleaned)
        except InvalidOperation:
            raise ValueError(f"not a number: {amount!r}")
    else:
        raise TypeError(f"unsupported type: {type(amount).__name__}")

    if not value.is_finite():
        raise ValueError("amount must be a finite number")
    if value < 0:
        raise ValueError("negative amounts are not supported")

    value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if value > MAX_AMOUNT:
        raise ValueError("amount out of supported range")

    rubles = int(value)
    kopecks = int((value - rubles) * 100)

    words = []
    if rubles == 0:
        words.append("ноль")
    else:
        triplets = []
        n = rubles
        while n:
            triplets.append(n % 1000)
            n //= 1000
        for idx in range(len(triplets) - 1, -1, -1):
            t = triplets[idx]
            if t == 0:
                continue
            forms = GROUPS[idx]
            words.extend(_triplet(t, forms[3]))
            if idx > 0:
                words.append(_plural(t, forms))
    # ruble unit word agrees with the full ruble amount
    words.append(_plural(rubles, RUB))

    text = " ".join(words)
    text = text[:1].upper() + text[1:]
    return f"{text} {kopecks:02d} {_plural(kopecks, KOP)}"
