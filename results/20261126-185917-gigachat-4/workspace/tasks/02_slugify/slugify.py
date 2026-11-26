import re

TRANSLIT = {
    "а": "a", "А": "a", "б": "b", "Б": "b", "в": "v", "В": "v",
    "г": "g", "Г": "g", "д": "d", "Д": "d", "е": "e", "Е": "e",
    "ё": "e", "Ё": "e", "ж": "zh", "Ж": "zh", "з": "z", "З": "z",
    "и": "i", "И": "i", "й": "y", "Й": "y", "к": "k", "К": "k",
    "л": "l", "Л": "l", "м": "m", "М": "m", "н": "n", "Н": "n",
    "о": "o", "О": "o", "п": "p", "П": "p", "р": "r", "Р": "r",
    "с": "s", "С": "s", "т": "t", "Т": "t", "у": "u", "У": "u",
    "ф": "f", "Ф": "f", "х": "kh", "Х": "kh", "ц": "ts", "Ц": "ts",
    "ч": "ch", "Ч": "ch", "ш": "sh", "Ш": "sh", "щ": "shch", "Щ": "shch",
    "ъ": "", "Ъ": "", "ы": "y", "Ы": "y", "ь": "", "Ь": "",
    "э": "e", "Э": "e", "ю": "yu", "Ю": "yu", "я": "ya", "Я": "ya",
}


def _translit(text):
    out = []
    for ch in text:
        out.append(TRANSLIT.get(ch, ch))
    return "".join(out).lower()


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", sep, s)
    s = s.strip(sep)
    if len(s) > max_len:
        head = s[:max_len]
        if len(s) > max_len and s[max_len] == sep:
            s = head
        elif sep in head:
            s = head[: head.rfind(sep)]
        else:
            s = head
        s = s.rstrip(sep)
    if not s:
        s = "n-a"
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    slug = base
    n = 2
    while slug in existing:
        suffix = f"{sep}{n}"
        allowed = max_len - len(suffix)
        if allowed < 0:
            allowed = 0
        base_cut = base[:allowed].rstrip(sep)
        slug = f"{base_cut}{suffix}"
        n += 1
    return slug
