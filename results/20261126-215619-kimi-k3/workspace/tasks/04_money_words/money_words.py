from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


ONES_M = ['', 'один', 'два', 'три', 'четыре', 'пять', 'шесть', 'семь', 'восемь', 'девять']
ONES_F = ['', 'одна', 'две', 'три', 'четыре', 'пять', 'шесть', 'семь', 'восемь', 'девять']
TEENS = ['десять', 'одиннадцать', 'двенадцать', 'тринадцать', 'четырнадцать',
         'пятнадцать', 'шестнадцать', 'семнадцать', 'восемнадцать', 'девятнадцать']
TENS = ['', '', 'двадцать', 'тридцать', 'сорок', 'пятьдесят', 'шестьдесят', 'семьдесят', 'восемьдесят', 'девяносто']
HUNDREDS = ['', 'сто', 'двести', 'триста', 'четыреста', 'пятьсот', 'шестьсот', 'семьсот', 'восемьсот', 'девятьсот']


def _plural(n, forms):
    # forms = (рубль, рубля, рублей)
    n = abs(n) % 100
    if 11 <= n % 100 <= 19:
        return forms[2]
    n = n % 10
    if n == 1:
        return forms[0]
    if 2 <= n <= 4:
        return forms[1]
    return forms[2]


def _triplet(n, feminine=False):
    if n == 0:
        return []
    ones = ONES_F if feminine else ONES_M
    parts = []
    h = n // 100
    t = (n % 100) // 10
    o = n % 10
    if h:
        parts.append(HUNDREDS[h])
    if t == 1:
        parts.append(TEENS[o])
    else:
        if t:
            parts.append(TENS[t])
        if o:
            parts.append(ones[o])
    return parts


def amount_in_words(amount):
    if isinstance(amount, bool):
        raise TypeError('bool not accepted')
    if isinstance(amount, float):
        raise TypeError('float not accepted')
    if isinstance(amount, int):
        d = Decimal(amount)
    elif isinstance(amount, Decimal):
        d = amount
    elif isinstance(amount, str):
        s = amount.strip().replace(' ', '').replace(',', '.')
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise ValueError('not a number')
    else:
        raise TypeError('unsupported type')

    d = d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    if d < 0 or d > Decimal('999999999999.99'):
        raise ValueError('out of range')

    rub = int(d)
    kop = int((d - rub) * 100)

    if rub == 0:
        rub_words = ['ноль']
        rub_form = _plural(0, ('рубль', 'рубля', 'рублей'))
    else:
        rub_words = []
        billions = rub // 10**9
        millions = (rub % 10**9) // 10**6
        thousands = (rub % 10**6) // 10**3
        rest = rub % 10**3
        if billions:
            rub_words += _triplet(billions)
            rub_words.append(_plural(billions, ('миллиард', 'миллиарда', 'миллиардов')))
        if millions:
            rub_words += _triplet(millions)
            rub_words.append(_plural(millions, ('миллион', 'миллиона', 'миллионов')))
        if thousands:
            rub_words += _triplet(thousands, feminine=True)
            rub_words.append(_plural(thousands, ('тысяча', 'тысячи', 'тысяч')))
        if rest:
            rub_words += _triplet(rest)
        rub_form = _plural(rub, ('рубль', 'рубля', 'рублей'))

    kop_form = _plural(kop, ('копейка', 'копейки', 'копеек'))
    words = ' '.join(rub_words)
    words = words[0].upper() + words[1:] if words else words
    return f'{words} {rub_form} {kop:02d} {kop_form}'
