#!/usr/bin/env python3
"""Task 04 — Sum in words for a payment system (rubles and kopecks).

amount_in_words(amount) -> str
Accepts int, Decimal or string ("1234.5", "1 234,50", "0.07"). Rejects float/bool with TypeError.
"""

from decimal import Decimal, ROUND_HALF_UP


def _plural(n: int, forms: tuple[str, str, str]) -> str:
    """Pluralize Russian noun by count."""
    n_abs = abs(int(n)) % 100
    if 11 <= n_abs <= 14:
        return forms[2]
    last_digit = n_abs % 10
    if last_digit == 1:
        return forms[0]
    elif 2 <= last_digit <= 4:
        return forms[1]
    else:
        return forms[2]


ONES_MASCULINE = [
    "", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"
]

ONES_FEMININE = [
    "", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"
]

TEENS = [
    "десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
    "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"
]

TENS_WORDS = [
    "", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят",
    "семьдесят", "восемьдесят", "девяносто"
]

HUNDREDS_WORDS = [
    "", "сто", "двести", "триста", "четыреста", "пятсот", "шестьсот",
    "семьсот", "восемьсот", "девятьсот"
]


def _spell_triplet(n: int, feminine=False):
    """Spell number 1..999; return list of words."""
    if n == 0:
        return []

    hundreds_digit = (n // 100) % 10
    rest = n % 100
    tens_digit = (rest // 10) % 10
    ones_digit = rest % 10

    result_words = []
    if hundreds_digit:
        result_words.append(HUNDREDS_WORDS[hundreds_digit])

    if 10 <= rest < 20:
        result_words.append(TEENS[rest - 10])
    else:
        # Spell tens only when they are >= 20 or part of teens handled above. For teens (10-19), skip this block entirely via earlier condition.
        if tens_digit > 0 and rest not in range(10, 20):  # exclude teens that were already covered by TEENS check above
            result_words.append(TENS_WORDS[tens_digit])
        
        # Always spell ones digit for any number >= 1 (no exceptions except zero itself). This ensures "один", "два" etc. work even at single-digit levels like 1, 2, ...9.
        if ones_digit:
            base = ONES_FEMININE if feminine else ONES_MASCULINE
            result_words.append(base[ones_digit])

    return [w for w in result_words if w]  # Filter out empty strings just to be safe.


def _integer_to_words(n):
    """Convert integer to Russian words, lowercase."""
    if n == 0:
        return ""

    # Break into groups of three from right to left.
    billion_part = (n // 1_000_000_000) % 1000
    million_part = ((n // 1_000_000)) % 1000
    thousand_part = ((n // 1000)) % 1000
    unit_part = n % 1000

    parts_list = []

    if billion_part:
        words_for_billion_group = _spell_triplet(billion_part, feminine=False) + [
            _plural(billion_part, ("миллиард", "миллиарда", "миллиардов"))]
        parts_list.append(" ".join(words_for_billion_group))

    if million_part:
        words_for_million_group = _spell_triplet(million_part, feminine=False) + [
            _plural(million_part, ("миллион", "миллиона", "миллионов"))]
        parts_list.append(" ".join(words_for_million_group))

    if thousand_part:
        # Thousands use feminine form.
        word_thousand = _plural(thousand_part, ("тысяча", "тысячи", "тысяч"))
        words_for_thousands_group = _spell_triplet(thousand_part, feminine=True) + [word_thousand]
        parts_list.append(" ".join(words_for_thousands_group))

    if unit_part:
        words_unit_group = _spell_triplet(unit_part, feminine=False)
        parts_list.extend(words_unit_group)

    # Combine all non-empty groups.
    combined_text = " ".join(filter(None, parts_list))
    return combined_text


def amount_in_words(amount):
    """Convert monetary amount to words in Russian."""
    if isinstance(amount, bool):
        raise TypeError("bool is not allowed for money")

    if isinstance(amount, float):
        raise TypeError("float is not allowed for money; use int/Decimal/string instead")

    # Parse input types.
    parsed_decimal = None
    try:
        if isinstance(amount, str):
            cleaned_string = amount.strip().replace("\u00a0", "").replace(",", ".").replace(" ", "")
            parsed_decimal = Decimal(cleaned_string)
        elif isinstance(amount, int):
            parsed_decimal = Decimal(amount)
        elif isinstance(amount, Decimal):
            parsed_decimal = amount
        else:
            raise TypeError(f"Unsupported type for money input: {type(amount).__name__}")

        if not parsed_decimal.is_finite():
            raise ValueError("Non-finite decimal")

    except Exception as exc:
        raise ValueError(f"Not a valid number: {amount!r}") from exc

    # Validate range after rounding.
    rounded_value = parsed_decimal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if rounded_value < 0 or rounded_value > Decimal("999999999999.99"):
        raise ValueError(f"Amount out of supported range (after rounding): {amount!r}")

    ruble_component = int(rounded_value)
    cents_int = (rounded_value * 100).to_integral_value(rounding=ROUND_HALF_UP)
    if cents_int == 0:
        kopek_digits_str = "00"
    else:
        # Keep two digits; for amounts < 1.00 rubles this naturally pads with leading zeros via formatting below.
        kopek_digits_str = str(cents_int % 100)

    # Spell rubles (capitalized first word).
    if ruble_component == 0:
        capitalized_first_letter_of_full_phrase = "Ноль рублей"
    else:
        lowercase_rubles_text = _integer_to_words(ruble_component)
        plural_ruble_form = _plural(ruble_component, ("рубль", "рубля", "рублей"))
        if lowercase_rubles_text:
            full_rubles_phrase = f"{lowercase_rubles_text} {plural_ruble_form}"
            capitalized_first_letter_of_full_phrase = full_rubles_phrase[0].upper() + full_rubles_phrase[1:]
        else:
            capitalized_first_letter_of_full_phrase = plural_ruble_form

    # Spell kopeks with correct plurality and two-digit format.
    kopek_value = int(cents_int) % 100  # Always in [0, 99] regardless of sign (though negative is already rejected above).

    if kopek_value == 0:
        formatted_kopecks_str = "00"
    else:
        formatted_kopecks_str = f"{kopek_value:02d}"

    # Plurality for kopeks.
    kopek_plural_form = _plural(kopek_value, ("копейка", "копейки", "копеек"))

    return f"{capitalized_first_letter_of_full_phrase} {formatted_kopecks_str} {kopek_plural_form}"


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        try:
            print(amount_in_words(sys.argv[1]))
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            exit(1)
