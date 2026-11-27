import re

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _translit(text):
    out = []
    for ch in text.lower():  # приводим к нижнему регистру для сопоставления
        out.append(TRANSLIT.get(ch, ch))
    return "".join(out)


def slugify(text, max_len=50, sep="-"):
    # транслитерация
    s = _translit(text)
    # заменяем последовательности не-латиницы/цифр на один разделитель
    # строим новую строку
    result = []
    prev_bad = False
    for ch in s:
        if 'a' <= ch <= 'z' or '0' <= ch <= '9':
            result.append(ch)
            prev_bad = False
        else:
            if not prev_bad:
                result.append(sep)
                prev_bad = True
            # иначе пропускаем — уже добавлен разделитель
    s = ''.join(result)
    # убрать разделители в начале и конце
    s = s.strip(sep)
    # если пустая строка → "n-a"
    if not s:
        return "n-a"
    # ограничение длины
    if len(s) > max_len:
        # первые max_len символов
        prefix = s[:max_len]
        # следующий символ после них (если есть) — проверяем на разделитель
        next_char = s[max_len] if len(s) > max_len else None
        if next_char is None or next_char == sep:
            # готовый результат
            s = prefix
        else:
            # ищем последний разделитель внутри prefix
            last_sep = prefix.rfind(sep)
            if last_sep != -1:
                s = prefix[:last_sep]
            else:
                # разделителя нет — режем ровно по max_len
                s = prefix
        # убрать висящий разделитель на конце (может появиться после обрезки)
        s = s.rstrip(sep)
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        # сколько символов нужно для суффикса
        suffix_len = len(suffix)
        allowed_base_len = max_len - suffix_len
        if allowed_base_len <= 0:
            # даже база не помещается, уменьшаем длину базы до 1 символа?
            # такого в примерах нет, но по логике: обрезаем основу до 0?
            # лучше вернуть базовый слаг с суффиксом, игнорируя max_len?
            # В примере: "abcdefghij" max_len=10, base="abcdefghij" (10 символов)
            # суффикс "-2" не помещается, основа обрезается до 8 символов "abcdefgh"
            # и получается "abcdefgh-2".
            # реализуем:
            # основа обрезается справа на suffix_len символов
            # но висящий разделитель на конце основы убирается
            # затем добавляется суффикс.
            # Если основа после обрезки станет пустой? Не должно.
            base_cut = base[:max_len]  # берем первые max_len символов
            # убираем висящий разделитель справа
            base_cut = base_cut.rstrip(sep)
            # если после обрезки осталось 0 символов, то base_cut пуст — такого не должно быть
            slug = base_cut + suffix
        else:
            # основа может быть обрезана, если её длина > allowed_base_len
            if len(base) > allowed_base_len:
                # обрезаем справа на нужное число символов (без учёта границ слов)
                cut_len = len(base) - allowed_base_len
                base_cut = base[:-cut_len] if cut_len > 0 else base
                # убрать висящий разделитель на конце основы
                base_cut = base_cut.rstrip(sep)
                slug = base_cut + suffix
            else:
                slug = base + suffix
        if slug not in existing:
            return slug
        n += 1


# Проверочные вызовы для самопроверки
if __name__ == "__main__":
    # Примеры из условия
    print(slugify("Привет, Мир!"))  # "privet-mir"
    print(slugify("  Щука и Ёжик  "))  # "shchuka-i-ezhik"
    print(slugify("Объявление №5 — съёмка 2026"))  # "obyavlenie-5-semka-2026"
    print(slugify("Хорошо --- очень!!!"))  # "khorosho-ochen"
    print(slugify("!!!"))  # "n-a"
    print(slugify("Цена 100 рублей", sep="_"))  # "tsena_100_rubley"
    print(slugify("alpha beta gamma", max_len=12))  # "alpha-beta"
    print(slugify("alpha beta gamma", max_len=10))  # "alpha-beta"
    print(slugify("supercalifragilistic", max_len=5))  # "super"
    print(unique_slug("Привет мир", {"privet-mir"}))  # "privet-mir-2"
    print(unique_slug("Привет мир", {"privet-mir", "privet-mir-2"}))  # "privet-mir-3"
    print(unique_slug("abcdefghij", {"abcdefghij"}, max_len=10))  # "abcdefgh-2"
