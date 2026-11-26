from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

_UNITS_M = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
_UNITS_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
_TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать",
          "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
_TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят",
         "восемьдесят", "девяносто"]
_HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот",
             "восемьсот", "девятьсот"]

_SCALES = [
    (10**9, "миллиард", "миллиарда", "миллиардов", "M"),
    (10**6, "миллион", "миллиона", "миллионов", "M"),
    (10**3, "тысяча", "тысячи", "тысяч", "F"),
]


def _group_words(n, gender):
    # n in 0..999
    parts = []
    h = n // 100
    t = (n // 10) % 10
    u = n % 10
    if h:
        parts.append(_HUNDREDS[h])
    if t == 1:
        parts.append(_TEENS[u])
    else:
        if t >= 2:
            parts.append(_TENS[t])
        if u:
            units = _UNITS_F if gender == "F" else _UNITS_M
            parts.append(units[u])
    return parts


def _scale_form(n, one, few, many):
    last2 = n % 100
    last = n % 10
    if 11 <= last2 <= 19:
        return many
    if last == 1:
        return one
    if 2 <= last <= 4:
        return few
    return many


def _int_to_words(n):
    if n == 0:
        return "Ноль"
    words = []
    remaining = n
    for scale_val, one, few, many, gender in _SCALES:
        if remaining >= scale_val:
            g = remaining // scale_val
            remaining = remaining % scale_val
            gwords = _group_words(g, gender)
            words.extend(gwords)
            words.append(_scale_form(g, one, few, many))
    # ones (masculine)
    if remaining > 0:
        words.extend(_group_words(remaining, "M"))
    return " ".join(w for w in words if w).capitalize()


def _rubles_form(n):
    return _scale_form(n, "рубль", "рубля", "рублей")


def _kopecks_form(n):
    return _scale_form(n, "копейка", "копейки", "копеек")


def amount_in_words(amount):
    if isinstance(amount, bool):
        raise TypeError("float/bool not allowed")
    if isinstance(amount, float):
        raise TypeError("float not allowed")
    if isinstance(amount, Decimal):
        dec = amount
    elif isinstance(amount, int):
        dec = Decimal(amount)
    elif isinstance(amount, str):
        s = amount.strip().replace(" ", "").replace(",", ".")
        try:
            dec = Decimal(s)
        except (InvalidOperation, ValueError):
            raise ValueError("not a number")
    else:
        raise TypeError("unsupported type")
    # round to 2
    try:
        dec = dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        raise ValueError("invalid")
    if dec < 0:
        raise ValueError("negative")
    # check range
    max_val = Decimal("999999999999.99")
    if dec > max_val:
        raise ValueError("out of range")
    rubles = int(dec.to_integral_value(rounding=ROUND_HALF_UP))  # careful: after quantize, int part
    # Actually use quantized
    rubles_int = int(dec // 1)  # but dec may have .99
    # better:
    total_cents = int((dec * 100).to_integral_value(rounding=ROUND_HALF_UP))
    rubles_int = total_cents // 100
    kopecks_int = total_cents % 100
    words = _int_to_words(rubles_int)
    # lowercase? int_to_words capitalizes first. Need rubles word agreement. Rubles number words capitalize first letter of whole sum.
    # Already words begins capital. Ensure only first char cap? _int_to_words capitalizes whole joined? It capitalizes first char of string.
    ruble_word = _rubles_form(rubles_int)
    kopeck_word = _kopecks_form(kopecks_int)
    result = f"{words} {ruble_word} {kopecks_int:02d} {kopeck_word}"
    return result


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(amount_in_words(sys.argv[1]))