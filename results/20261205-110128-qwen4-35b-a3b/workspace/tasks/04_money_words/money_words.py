#!/usr/bin/env python3
"""Task 04: sum in words (rubles and kopecks) for payment forms."""
import re
from decimal import Decimal, ROUND_HALF_UP

_ONES_M = ["", "один", "два", "три", "четыре", "пять",
           "шесть", "семь", "восемь", "девять"]          # masculine (миллион/миллиард)
_ONES_F = ["", "одна", "две", "три", "четыре", "пять",
           "шесть", "семь", "восемь", "девять"]          # feminine (тысяча)
_TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят",
         "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
_TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
          "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
_HUNDREDS = {1: "сто", 2: "двести", 3: "триста", 4: "четыреста",
             5: "пятьсот", 6: "шестьсот", 7: "семьсот", 8: "восемьсот",
             9: "девятьсот"}


def _plural(n: int, one: str, few: str, many: str) -> str:
    n10 = abs(n) % 10
    n100 = abs(n) % 100
    if n10 == 1 and n100 != 11:
        return one
    if 2 <= n10 <= 4 and (n100 < 12 or n100 > 14):
        return few
    return many


def _triplet_words(n: int, ones_table) -> list:
    """Words for a group of 0..999 without any scale phrase."""
    words = []
    hundreds = n // 100
    rest = n % 100
    if hundreds:
        words.append(_HUNDREDS[hundreds])
    if rest:
        if rest < 10:
            words.append(ones_table[rest])
        elif rest < 20:
            words.append(_TEENS[rest - 10])
        else:
            words.append(_TENS[rest // 10])
            if rest % 10:
                words.append(ones_table[rest % 10])
    return words


def _tysyacha_form(n: int) -> str:
    n10, n100 = n % 10, n % 100
    if n10 == 1 and n100 != 11:
        return "тысяча"
    if 2 <= n10 <= 4 and (n100 < 12 or n100 > 14):
        return "тысячи"
    return "тысяч"


def _int_to_words(value: int) -> str:
    """Full spelling of a non-negative integer up to 999_999_999_999."""
    if value == 0:
        return "ноль"
    # groups: (value, scale) from most significant; None = last (no scale)
    miliards = value // 10 ** 9 % 1000
    millions = value // 10 ** 6 % 1000
    tysyachi = value // 10 ** 3 % 1000
    last = value % 1000

    parts = []
    if miliards:
        parts += _triplet_words(miliards, _ONES_M)
        parts.append(_plural(miliards, "миллиард", "миллиарда", "миллиардов"))
    if millions:
        parts += _triplet_words(millions, _ONES_M)
        parts.append(_plural(millions, "миллион", "миллиона", "миллионов"))
    if tysyachi:
        parts += _triplet_words(tysyachi, _ONES_F)
        parts.append(_tysyacha_form(tysyachi))
    if last:
        # Rubles context is masculine: один рубль (never одна).
        parts += _triplet_words(last, _ONES_M)
    return " ".join(parts)


def _parse_amount(amount) -> Decimal:
    if isinstance(amount, bool):
        raise TypeError("bool is not accepted for money")
    if isinstance(amount, float):
        raise TypeError("float is not accepted; use int, Decimal or str")
    if isinstance(amount, int):
        return Decimal(amount)
    if isinstance(amount, Decimal):
        return amount
    if isinstance(amount, str):
        s = amount.strip().replace("\u00a0", " ").replace(" ", "")
        s = s.replace(",", ".")
        if not re.fullmatch(r"[+-]?\d*(?:\.\d*)?", s) or s in ("", "+", "-", ".", "-.", "+."):
            raise ValueError(f"not a number: {amount!r}")
        try:
            return Decimal(s)
        except Exception as e:
            raise ValueError(f"not a number: {amount!r}") from e
    raise TypeError(f"unsupported type: {type(amount).__name__}")


def amount_in_words(amount) -> str:
    d = _parse_amount(amount)
    if not d.is_finite():
        raise ValueError("not finite")
    if d < 0:
        raise ValueError("negative amounts are not supported")
    # Round to kopecks, half up.
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    rubles = int(d // 1)
    kopecks = int((d - rubles) * 100)
    if rubles > 999_999_999_999:
        raise ValueError("amount out of supported range")

    r_word = _int_to_words(rubles).capitalize()
    rub_form = _plural(rubles, "рубль", "рубля", "рублей")
    kop_form = _plural(kopecks, "копейка", "копейки", "копеек")
    return f"{r_word} {rub_form} {kopecks:02d} {kop_form}"


if __name__ == "__main__":
    tests = [
        (amount_in_words(0), "Ноль рублей 00 копеек"),
        (amount_in_words("1"), "Один рубль 00 копеек"),
        (amount_in_words("2.01"), "Два рубля 01 копейка"),
        (amount_in_words("11.11"), "Одиннадцать рублей 11 копеек"),
        (amount_in_words("21.22"), "Двадцать один рубль 22 копейки"),
        (amount_in_words("1 234,50"), "Одна тысяча двести тридцать четыре рубля 50 копеек"),
        (amount_in_words(2000), "Две тысячи рублей 00 копеек"),
        (amount_in_words("1000001"), "Один миллион один рубль 00 копеек"),
        (amount_in_words("0.005"), "Ноль рублей 01 копейка"),
        (amount_in_words("999999999999.99"),
         "Девятьсот девяносто девять миллиардов девятьсот "
         "девяносто девять миллионов девятьсот девяносто "
         "девять тысяч девятьсот девяносто девять рублей "
         "99 копеек"),
    ]
    fails = 0
    for got, expected in tests:
        if got != expected:
            fails += 1
            print(f"FAIL:\n got={got!r}\n exp={expected!r}")
    print("EXAMPLES OK" if not fails else f"{fails} EXAMPLES FAILED")

    errs = 0
    for bad in [-1, "-0.5", "abc", "", "1.2.3"]:
        try:
            amount_in_words(bad)
            print(f"FAIL no error for {bad!r}"); errs += 1
        except ValueError:
            pass
    # Range overflow after rounding and direct overflow.
    try:
        amount_in_words(Decimal("999999999999.995"))
        print("FAIL no range error for 999999999999.995"); errs += 1
    except ValueError:
        pass
    try:
        amount_in_words(1_000_000_000_000)
        print("FAIL no error for 1e12"); errs += 1
    except ValueError:
        pass
    # float / bool must raise TypeError (not caught by ValueError branch above).
    try:
        amount_in_words(1.5)
        print("FAIL no error for float"); errs += 1
    except TypeError:
        pass
    except Exception as e:
        print(f"FAIL wrong exception type for float: {e}"); errs += 1
    try:
        amount_in_words(True)
        print("FAIL no error for bool"); errs += 1
    except TypeError:
        pass
    # Decimal input accepted.
    if amount_in_words(Decimal("0.5")) != "Ноль рублей 50 копеек":
        print("FAIL Decimal input"); errs += 1
    print("ERROR CASES OK" if not errs else f"{errs} ERROR CASES FAILED")