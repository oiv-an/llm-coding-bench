from decimal import Decimal, ROUND_HALF_UP


def _parse_amount(amount):
    if isinstance(amount, bool):
        raise TypeError("bool not allowed")
    if isinstance(amount, float):
        raise TypeError("float not allowed")
    if isinstance(amount, int):
        d = Decimal(amount)
    elif isinstance(amount, str):
        s = amount.replace(" ", "").replace(",", ".")
        try:
            d = Decimal(s)
        except Exception:
            raise ValueError("invalid number")
    elif isinstance(amount, Decimal):
        d = amount
    else:
        raise TypeError("unsupported type")
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    max_val = Decimal("999999999999.99")
    if d < 0 or d > max_val:
        raise ValueError("out of range")
    return d


ONES_M = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
ONES_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать",
         "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот"]


def _spell_three(n, female):
    parts = []
    h = n // 100
    t = (n // 10) % 10
    u = n % 10
    if h:
        parts.append(HUNDREDS[h])
    if t == 1:
        parts.append(TEENS[u])
    else:
        if t >= 2:
            parts.append(TENS[t])
        if u:
            parts.append(ONES_F[u] if female else ONES_M[u])
    return " ".join(parts)


def _plural(n, one, few, many):
    r = n % 100
    if 11 <= r <= 19:
        return many
    u = r % 10
    if u == 1:
        return one
    if 2 <= u <= 4:
        return few
    return many


def amount_in_words(amount):
    d = _parse_amount(amount)
    total_cents = int((d * 100).to_integral_value(rounding=ROUND_HALF_UP))
    rub_int = total_cents // 100
    kop = total_cents % 100

    b = rub_int // 1000000000
    rem = rub_int % 1000000000
    m = rem // 1000000
    rem %= 1000000
    th = rem // 1000
    on = rem % 1000

    tokens = []
    if b:
        tokens.append(_spell_three(b, False))
        tokens.append(_plural(b, "миллиард", "миллиарда", "миллиардов"))
    if m:
        tokens.append(_spell_three(m, False))
        tokens.append(_plural(m, "миллион", "миллиона", "миллионов"))
    if th:
        tokens.append(_spell_three(th, True))
        tokens.append(_plural(th, "тысяча", "тысячи", "тысяч"))
    if rub_int == 0:
        tokens.append("ноль")
    else:
        if on:
            tokens.append(_spell_three(on, False))

    # capitalize first
    if not tokens:
        rub_str = "Ноль"
    else:
        first = tokens[0].capitalize()
        rest = " ".join(tokens[1:])
        rub_str = (first + (" " + rest if rest else "")).strip()

    if rub_int == 0:
        rub_str = "Ноль"

    ruble_word = _plural(rub_int, "рубль", "рубля", "рублей")
    kop_word = _plural(kop, "копейка", "копейки", "копеек")

    return f"{rub_str} {ruble_word} {kop:02d} {kop_word}"