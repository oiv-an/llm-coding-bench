#!/usr/bin/env python3
import decimal
from decimal import Decimal, ROUND_HALF_UP
import re


# словари
ONES = {
    0: '', 1: 'один', 2: 'два', 3: 'три', 4: 'четыре', 5: 'пять',
    6: 'шесть', 7: 'семь', 8: 'восемь', 9: 'девять',
    10: 'десять', 11: 'одиннадцать', 12: 'двенадцать', 13: 'тринадцать',
    14: 'четырнадцать', 15: 'пятнадцать', 16: 'шестнадцать', 17: 'семнадцать',
    18: 'восемнадцать', 19: 'девятнадцать'
}
TENS = {
    2: 'двадцать', 3: 'тридцать', 4: 'сорок', 5: 'пятьдесят',
    6: 'шестьдесят', 7: 'семьдесят', 8: 'восемьдесят', 9: 'девяносто'
}
HUNDREDS = {
    1: 'сто', 2: 'двести', 3: 'триста', 4: 'четыреста',
    5: 'пятьсот', 6: 'шестьсот', 7: 'семьсот', 8: 'восемьсот', 9: 'девятьсот'
}

THOUSANDS_FORMS = {
    'one': ('тысяча', 'тысячи', 'тысяч'),
    'mill': ('миллион', 'миллиона', 'миллионов'),
    'bill': ('миллиард', 'миллиарда', 'миллиардов')
}

# специальные формы для 1 и 2 в разряде тысяч (женский род)
ONE_TWO_THOUSAND = {1: 'одна', 2: 'две'}


def _pluralize(n: int, forms: tuple) -> str:
    """Выбрать форму для числа n (1, 2, 5)."""
    if n % 10 == 1 and n % 100 != 11:
        return forms[0]
    elif 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
        return forms[1]
    else:
        return forms[2]


def _convert_triplet(num: int, gender='male', is_thousands=False) -> str:
    """Преобразовать трёхзначное число (0-999) в слова.
    
    gender: 'male' (миллионы, миллиарды) или 'female' (тысячи).
    is_thousands: если True, для 1 и 2 используются формы одна/две.
    """
    if num == 0:
        return ''
    
    result = []
    
    hundreds_digit = num // 100
    if hundreds_digit:
        result.append(HUNDREDS[hundreds_digit])
    
    tens_units = num % 100
    if tens_units < 20:
        if tens_units:
            if is_thousands and tens_units in (1, 2):
                result.append(ONE_TWO_THOUSAND[tens_units])
            else:
                result.append(ONES[tens_units])
    else:
        tens_digit = tens_units // 10
        units_digit = tens_units % 10
        result.append(TENS[tens_digit])
        if units_digit:
            if is_thousands and units_digit in (1, 2):
                result.append(ONE_TWO_THOUSAND[units_digit])
            else:
                result.append(ONES[units_digit])
    
    return ' '.join(result)


def _convert_integer(num: int) -> str:
    """Преобразовать число от 0 до 999_999_999_999."""
    if num == 0:
        return 'ноль'
    
    # разбиваем на тройки
    billions = (num // 1_000_000_000) % 1000
    millions = (num // 1_000_000) % 1000
    thousands = (num // 1000) % 1000
    units = num % 1000
    
    parts = []
    
    if billions:
        billions_text = _convert_triplet(billions, gender='male')
        if billions_text:
            parts.append(billions_text + ' ' + _pluralize(billions, THOUSANDS_FORMS['bill']))
    
    if millions:
        millions_text = _convert_triplet(millions, gender='male')
        if millions_text:
            parts.append(millions_text + ' ' + _pluralize(millions, THOUSANDS_FORMS['mill']))
    
    if thousands:
        # для тысяч женский род
        thousands_text = _convert_triplet(thousands, gender='female', is_thousands=True)
        if thousands_text:
            parts.append(thousands_text + ' ' + _pluralize(thousands, THOUSANDS_FORMS['one']))
    
    if units or num == 0:
        units_text = _convert_triplet(units, gender='male')
        if units_text:
            parts.append(units_text)
        elif num == 0:
            parts.append('ноль')
    
    return ' '.join(parts)


def amount_in_words(amount) -> str:
    """
    Преобразует денежную сумму в пропись.
    
    Поддерживаемые типы: int, Decimal, str.
    """
    # проверка типа
    if isinstance(amount, bool):
        raise TypeError('bool не поддерживается')
    if isinstance(amount, float):
        raise TypeError('float не поддерживается')
    
    # преобразование в строку и нормализация
    if isinstance(amount, Decimal):
        amount_str = str(amount).strip()
    elif isinstance(amount, int):
        amount_str = str(amount)
    elif isinstance(amount, str):
        amount_str = amount.strip()
    else:
        raise TypeError('Неподдерживаемый тип')
    
    # замена запятой на точку, удаление пробелов
    amount_str = amount_str.replace(',', '.').replace(' ', '')
    
    # проверка формата
    if not re.fullmatch(r'-?\d+(\.\d+)?', amount_str):
        raise ValueError('Неверный формат числа')
    
    decimal_amount = Decimal(amount_str)
    
    # проверка диапазона
    if decimal_amount < Decimal('0') or decimal_amount > Decimal('999999999999.99'):
        raise ValueError('Сумма вне допустимого диапазона')
    
    # округление до копеек
    decimal_amount = decimal_amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    
    # снова проверить диапазон после округления
    if decimal_amount > Decimal('999999999999.99'):
        raise ValueError('Сумма после округления превышает допустимый диапазон')
    
    # извлечение рублей и копеек
    rub = int(decimal_amount)
    kop = int((decimal_amount - Decimal(rub)) * 100)
    
    # преобразование рублей в слова
    rub_words = _convert_integer(rub)
    # заглавная первая буква
    rub_words = rub_words.capitalize()
    
    # форма рубля
    rub_form = _pluralize(rub, ('рубль', 'рубля', 'рублей'))
    
    # копейки двузначные
    kop_str = f'{kop:02d}'
    kop_form = _pluralize(kop, ('копейка', 'копейки', 'копеек'))
    
    return f'{rub_words} {rub_form} {kop_str} {kop_form}'


if __name__ == '__main__':
    # Примеры для проверки
    tests = [
        (0, "Ноль рублей 00 копеек"),
        ("1", "Один рубль 00 копеек"),
        ("2.01", "Два рубля 01 копейка"),
        ("11.11", "Одиннадцать рублей 11 копеек"),
        ("21.22", "Двадцать один рубль 22 копейки"),
        ("1 234,50", "Одна тысяча двести тридцать четыре рубля 50 копеек"),
        (2000, "Две тысячи рублей 00 копеек"),
        ("1000001", "Один миллион один рубль 00 копеек"),
        ("0.005", "Ноль рублей 01 копейка"),
        ("999999999999.99", "Девятьсот девяносто девять миллиардов девятьсот девяносто девять миллионов девятьсот девяносто девять тысяч девятьсот девяносто девять рублей 99 копеек"),
    ]
    for inp, expected in tests:
        try:
            res = amount_in_words(inp)
            if res == expected:
                print(f'OK: {inp} -> {res}')
            else:
                print(f'FAIL: {inp}')
                print(f'  ожидалось: {expected}')
                print(f'  получилось: {res}')
        except Exception as e:
            print(f'ERROR: {inp} -> {e}')