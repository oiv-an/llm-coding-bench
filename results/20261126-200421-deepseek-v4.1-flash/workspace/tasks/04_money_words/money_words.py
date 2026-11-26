from decimal import Decimal, ROUND_HALF_UP

ONES = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять",
        "десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать",
        "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят",
        "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот",
            "восемьсот", "девятьсот"]

ONES_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять",
          "десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать",
          "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]


def _three_digits(n, feminine=False):
    # n 0..999
    h = n // 100
    t = (n % 100) // 10
    o = n % 10
    parts = []
    if h:
        parts.append(HUNDREDS[h])
    if t == 1:
        # 10-19
        idx = 10 + o
        word = (ONES_F if feminine else ONES)[idx]
        parts.append(word)
    else:
        if t >= 2:
            parts.append(TENS[t])
        if o:
            lst = ONES_F if feminine else ONES
            parts.append(lst[o])
    return " ".join(parts).strip()


def _rubles_word(n):
    # n int
    # split into billions, millions, thousands, units
    billions = n // 1_000_000_000
    rem = n % 1_000_000_000
    millions = rem // 1_000_000
    rem = rem % 1_000_000
    thousands = rem // 1_000
    units = rem % 1_000

    chunks = []
    if billions:
        w = _three_digits(billions, feminine=False)
        # plural
        chunks.append(w)
        # add scale
        # determine form
        # handle forms: billion
        bmod = billions % 100
        if 11 <= bmod <= 19:
            scale = "миллиардов"
        else:
            last = billions % 10
            if last == 1:
                scale = "миллиард"
            elif last in (2, 3, 4):
                scale = "миллиарда"
            else:
                scale = "миллиардов"
        chunks[-1] = chunks[-1] + " " + scale
    if millions:
        w = _three_digits(millions, feminine=False)
        chunks.append(w)
        mmod = millions % 100
        if 11 <= mmod <= 19:
            scale = "миллионов"
        else:
            last = millions % 10
            if last == 1:
                scale = "миллион"
            elif last in (2, 3, 4):
                scale = "миллиона"
            else:
                scale = "миллионов"
        chunks[-1] = chunks[-1] + " " + scale
    if thousands:
        w = _three_digits(thousands, feminine=True)
        chunks.append(w)
        tmod = thousands % 100
        if 11 <= tmod <= 19:
            scale = "тысяч"
        else:
            last = thousands % 10
            if last == 1:
                scale = "тысяча"
            elif last in (2, 3, 4):
                scale = "тысячи"
            else:
                scale = "тысяч"
        chunks[-1] = chunks[-1] + " " + scale
    if units or n == 0:
        if n == 0:
            chunks.append("Ноль")
        else:
            w = _three_digits(units, feminine=False)
            if w:
                chunks.append(w)

    text = " ".join(chunks).strip()
    # capitalize first
    if text:
        text = text[0].upper() + text[1:]
    return text


def _rubles_form(n):
    mod = n % 100
    if 11 <= mod <= 19:
        return "рублей"
    last = n % 10
    if last == 1:
        return "рубль"
    if last in (2, 3, 4):
        return "рубля"
    return "рублей"


def _kopecks_form(n):
    mod = n % 100
    if 11 <= mod <= 19:
        return "копеек"
    last = n % 10
    if last == 1:
        return "копейка"
    if last in (2, 3, 4):
        return "копейки"
    return "копеек"


def amount_in_words(amount):
    # type checks
    if isinstance(amount, bool):
        raise TypeError
    if isinstance(amount, float):
        raise TypeError
    if isinstance(amount, int):
        dec = Decimal(amount)
    elif isinstance(amount, Decimal):
        dec = amount
    elif isinstance(amount, str):
        s = amount.replace(" ", "").replace(",", ".")
        try:
            dec = Decimal(s)
        except Exception:
            raise ValueError
    else:
        raise TypeError

    if dec < 0:
        raise ValueError

    # round to 2 decimals half up
    dec = dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # range check
    MAX = Decimal("999999999999.99")
    if dec > MAX:
        raise ValueError

    rubles = int(dec.to_integral_value(rounding=ROUND_HALF_UP))  # floor? need
    # better: split
    # use to_eng_string
    rub_int = int(dec.scaleb(2).to_integral_value() // 100) if False else None
    # compute properly:
    total_cents = int((dec * 100).to_integral_value(rounding=ROUND_HALF_UP))
    rubles = total_cents // 100
    kopecks = total_cents % 100

    if rubles > 999999999999:
        raise ValueError

    rub_text = _rubles_word(rubles)
    rub_form = _rubles_form(rubles)
    kop_str = f"{kopecks:02d}"
    kop_form = _kopecks_form(kopecks)

    return f"{rub_text} {rub_form} {kop_str} {kop_form}"
