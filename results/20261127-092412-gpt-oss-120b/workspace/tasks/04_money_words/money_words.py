# money_words.py
# Решение задачи 04: преобразование денежной суммы в строку прописью (русский язык).

from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Union

# --------------------- Константы ---------------------
UNITS = [
    "ноль", "один", "два", "три", "четыре", "пять", "шесть",
    "семь", "восемь", "девять", "десять", "одиннадцать", "двенадцать",
    "тринадцать", "четырнадцать", "пятнадцать", "шестнадцать",
    "семнадцать", "восемнадцать", "девятнадцать",
]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят",
        "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста",
            "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот"]

# Формы родов для тысяч (женский), миллионов и миллиардов (мужской)
SCALE_FORMS = [
    ("", "", ""),  # единицы – без названия группы
    ("тысяча", "тысячи", "тысяч"),
    ("миллион", "миллиона", "миллионов"),
    ("миллиард", "миллиарда", "миллиардов"),
]

RUBLE_FORMS = ("рубль", "рубля", "рублей")
KOPEK_FORMS = ("копейка", "копейки", "копеек")

# --------------------- Вспомогательные функции ---------------------

def _choose_form(number: int, forms: tuple) -> str:
    """Возвращает правильную форму слова в зависимости от числа.
    forms – кортеж из трёх форм: (един., 2‑4, остальные).
    """
    n = abs(number) % 100
    if 11 <= n <= 14:
        return forms[2]
    n = n % 10
    if n == 1:
        return forms[0]
    if 2 <= n <= 4:
        return forms[1]
    return forms[2]


def _triple_to_words(num: int, gender: str = "m") -> str:
    """Преобразует число от 0 до 999 в словесное представление.
    gender – "m" (мужской) или "f" (женский) – влияет только на 1 и 2.
    """
    if not (0 <= num < 1000):
        raise ValueError("Triple out of range")
    words = []
    hundreds = num // 100
    tens_units = num % 100
    if hundreds:
        words.append(HUNDREDS[hundreds])
    if tens_units < 20:
        if tens_units:
            # единицы с учётом рода
            if tens_units == 1:
                words.append("один" if gender == "m" else "одна")
            elif tens_units == 2:
                words.append("два" if gender == "m" else "две")
            else:
                words.append(UNITS[tens_units])
        # если tens_units == 0 и есть сотни – ничего не добавляем
    else:
        tens = tens_units // 10
        units = tens_units % 10
        words.append(TENS[tens])
        if units:
            if units == 1:
                words.append("один" if gender == "m" else "одна")
            elif units == 2:
                words.append("два" if gender == "m" else "две")
            else:
                words.append(UNITS[units])
    return " ".join(words)


def _integer_to_words(number: int) -> str:
    """Преобразует целую часть (0 … 999 999 999 999) в слова.
    Возвращает строку без начальной заглавной буквы (обработает позже).
    """
    if number == 0:
        return UNITS[0]
    parts = []
    # разбиваем на группы по 3 цифры, начиная с младших
    groups = []
    while number > 0:
        groups.append(number % 1000)
        number //= 1000
    for idx, grp in enumerate(groups):
        if grp == 0:
            continue
        gender = "m"
        if idx == 1:  # тысячи – женский род
            gender = "f"
        words = _triple_to_words(grp, gender)
        scale_name = ""
        if idx >= 1:
            scale_name = _choose_form(grp, SCALE_FORMS[idx])
            words = f"{words} {scale_name}" if words else scale_name
        parts.append(words)
    # группы идут от младших к старшим, поэтому инвертируем
    return " ".join(reversed(parts))

# --------------------- Основная функция ---------------------

def amount_in_words(amount: Union[int, Decimal, str]) -> str:
    """Возвращает строку, описывающую сумму прописью.
    Поддерживаемый диапазон: 0 … 999 999 999 999.99.
    """
    # ---------- типы и проверка ----------
    if isinstance(amount, bool):
        raise TypeError("bool is not a valid amount type")
    if isinstance(amount, float):
        raise TypeError("float is not allowed for monetary amounts")
    # Приводим к Decimal
    if isinstance(amount, int):
        dec_val = Decimal(amount)
    elif isinstance(amount, Decimal):
        dec_val = amount
    elif isinstance(amount, str):
        # Удаляем пробелы, заменяем запятую точкой
        cleaned = amount.replace(" ", "").replace(",", ".")
        try:
            dec_val = Decimal(cleaned)
        except InvalidOperation as e:
            raise ValueError(f"Invalid monetary string: {amount}") from e
    else:
        raise TypeError("Unsupported amount type")

    # ---------- проверка диапазона и округление ----------
    # Округляем до копеек (2 знака) по правилу «половина вверх»
    dec_val = dec_val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if dec_val < 0 or dec_val > Decimal('999999999999.99'):
        raise ValueError("Amount out of supported range")

    # ---------- разбор рубли‑копейки ----------
    rubles = int(dec_val // 1)
    kopecks = int((dec_val - rubles) * 100)

    rubles_words = _integer_to_words(rubles)
    ruble_word = _choose_form(rubles, RUBLE_FORMS)
    kopeck_word = _choose_form(kopecks, KOPEK_FORMS)
    kopecks_str = f"{kopecks:02d}"

    result = f"{rubles_words} {ruble_word} {kopecks_str} {kopeck_word}"
    # Делать первую букву заглавной
    return result[0].upper() + result[1:]
