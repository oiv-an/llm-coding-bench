from decimal import Decimal, ROUND_HALF_UP

MAX_AMOUNT = Decimal("999999999999.99")

HUNDREDS = [
    "", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот",
]

SMALL = [
    "ноль", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять",
]
TEENS = {
    11: "одиннадцать", 12: "двенадцать", 13: "тринадцать", 14: "четырнадцать",
    15: "пятнадцать", 16: "шестнадцать", 17: "семнадцать", 18: "восемнадцать",
    19: "девятнадцать",
}
FEM_UNITS = [
    "", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять",
]
TENS = {
    20: "двадцать", 30: "тридцать", 40: "сорок", 50: "пятьдесят", 60: "шестьдесят",
    70: "семьдесят", 80: "восемьдесят", 90: "девяносто",
}
RUBLES = ("рубль", "рубля", "рублей")
KOPECKS = ("копейка", "копейки", "копеек")


def _unit(n):
    if n in TEENS:
        return TEENS[n]
    if n < 10:
        return SMALL[n]
    if n % 10 == 0:
        return TENS[n]
    return TENS[n - n % 10] + " " + SMALL[n % 10]


def _fem(n):
    if n in TEENS:
        return TEENS[n]
    if n < 10:
        return FEM_UNITS[n]
    if n % 10 == 0:
        return TENS[n]
    return TENS[n - n % 10] + " " + FEM_UNITS[n % 10]


def _small_words(n, fem=False):
    """Число до 999 прописью (или пусто)."""
    if n == 0:
        return ""
    h = n // 100
    r = n % 100
    parts = []
    if h:
        parts.append(HUNDREDS[h])
    if r:
        parts.append(_fem(r) if fem else _unit(r))
    return " ".join(parts)


def _plural(n, forms):
    if n % 100 in (11, 12, 13, 14):
        return forms[2]
    if n % 10 == 1:
        return forms[0]
    if n % 10 in (2, 3, 4):
        return forms[1]
    return forms[2]


def _million_word(m):
    if m == 1:
        return "миллион"
    if m % 100 in (2, 3, 4):
        return "миллиона"
    return "миллионов"


def _thousand_word(m):
    if m == 1:
        return "тысяча"
    if m % 100 in (2, 3, 4):
        return "тысячи"
    return "тысяч"


def _millard_word(m):
    if m == 1:
        return "миллиард"
    if m % 100 in (2, 3, 4):
        return "миллиона"
    return "миллиардов"


def _parse_amount(amount):
    if isinstance(amount, bool):
        raise TypeError("bool is not allowed")
    if isinstance(amount, float):
        raise TypeError("float is not allowed")
    if isinstance(amount, Decimal):
        d = amount
    elif isinstance(amount, int):
        d = Decimal(amount)
    elif isinstance(amount, str):
        s = amount.strip().replace(" ", "")
        if not s:
            raise ValueError("not a number")
        if "," in s:
            s = s.replace(",", ".")
        if not s.replace(".", "", 1).isdigit():
            raise ValueError("not a number")
        d = Decimal(s)
    else:
        raise TypeError("unsupported type")
    if d < 0:
        raise ValueError("negative amount")
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d > MAX_AMOUNT:
        raise ValueError("amount out of range")
    rubles = int(d)
    kopecks = int((d - Decimal(rubles)) * 100)
    return rubles, kopecks


def amount_in_words(amount) -> str:
    rubles, kopecks = _parse_amount(amount)
    if rubles == 0 and kopecks == 0:
        return "Ноль рублей 00 копеек"

    kopeck_word = "%02d %s" % (kopecks, _plural(kopecks, KOPECKS))
    parts = []

    b = rubles // 1_000_000_000
    m = (rubles // 1_000_000) % 1000
    t = (rubles // 1_000) % 1000
    r = rubles % 1000

    if b:
        parts.append("%s %s" % (_small_words(b), _millard_word(b)))
    if m:
        parts.append("%s %s" % (_small_words(m), _million_word(m)))
    if t:
        parts.append("%s %s" % (_small_words(t, fem=True), _thousand_word(t)))
    if r:
        parts.append("%s %s" % (_small_words(r), _plural(r, RUBLES)))
    elif not parts:
        parts.append("Ноль %s" % _plural(0, RUBLES))
    elif t:
        parts.append(_plural(rubles, RUBLES))

    result = " ".join(parts)
    return result + " " + kopeck_word


if __name__ == "__main__":
    cases = [0, "1", "2.01", "11.11", "21.22", "1 234,50", 2000, "1000001", "0.005",
             "999999999999.99", "100", "100000", 5, "1 000 001", "1000", "1000000", "1100",
             123456789012, "112", "121"]
    for c in cases:
        try:
            print(repr(c), "->", amount_in_words(c))
        except Exception as e:
            print(repr(c), "->", type(e).__name__, e)
