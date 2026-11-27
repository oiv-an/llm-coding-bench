# slugify.py
# Решение задачи 02: исправление генератора URL‑слагов.
# Требования реализованы согласно README.md.

import re
import itertools

# Транслитерация согласно таблице в условии
_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d",
    "е": "e", "ё": "e", "ж": "zh", "з": "z", "и": "i",
    "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
    "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
    "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "",
    "э": "e", "ю": "yu", "я": "ya",
}


def _translit(text: str) -> str:
    """Транслитерировать русский текст в латиницу.
    Возвращает уже приведённую к нижнему регистру строку.
    """
    # Приводим к нижнему регистру, включая кириллицу
    text = text.lower()
    out = []
    for ch in text:
        out.append(_TRANSLIT.get(ch, ch))
    return "".join(out)


def _collapse_separators(s: str, sep: str) -> str:
    """Заменить любую последовательность символов, отличных от a‑z0‑9, на один sep.
    Затем убрать ведущие/концевые sep.
    """
    # Оставляем только латинские буквы и цифры; всё остальное → sep (1 раз)
    s = re.sub(r"[^a-z0-9]+", sep, s)
    # Убираем sep в начале и в конце
    return s.strip(sep)


def slugify(text: str, max_len: int = 50, sep: str = "-") -> str:
    """Генерирует слаг согласно требованиям.
    1. Приведение к нижнему регистру и транслитерация.
    2. Замена всех прочих символов одним разделителем.
    3. Обрезка без разрезания слов.
    4. Если результат пустой → "n-a".
    """
    # 1. Транслитерация и нижний регистр
    s = _translit(text)
    # 2. Оставляем только a‑z0‑9, остальные → один sep
    s = _collapse_separators(s, sep)

    # Если после очистки строка пустая – сразу "n-a"
    if not s:
        return "n-a"

    # 3. Обрезка до max_len без разрезания слова
    if len(s) > max_len:
        # Срезаем первые max_len символов
        candidate = s[:max_len]
        # Если символ сразу после max_len (s[max_len]) – sep, можно оставить
        if s[max_len] != sep:
            # Ищем последний sep внутри candidate
            last_sep = candidate.rfind(sep)
            if last_sep != -1:
                candidate = candidate[:last_sep]
        # Убираем возможный висящий sep в конце
        s = candidate.rstrip(sep)
    else:
        s = s

    # Финальная проверка на пустоту
    if not s:
        return "n-a"
    return s


def unique_slug(text: str, existing: set, max_len: int = 50, sep: str = "-") -> str:
    """Генерирует уникальный слаг, не меняя набор existing.
    Если base уже существует – добавляет суффикс `sepN` (N >= 2) так, чтобы итоговая
    длина не превышала max_len.
    """
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base

    # Пробуем числа, начиная с 2
    for n in itertools.count(2):
        suffix = f"{sep}{n}"
        # Сколько символов можно оставить в основе?
        allowed_base_len = max_len - len(suffix)
        trimmed = base
        if len(base) > allowed_base_len:
            trimmed = base[:allowed_base_len]
            # Убираем висячий разделитель на конце основы
            trimmed = trimmed.rstrip(sep)
        candidate = f"{trimmed}{suffix}"
        if candidate not in existing:
            return candidate
    # Теоретически никогда не достигнет сюда
    raise RuntimeError("Не удалось найти свободный слаг")
