import re

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": " ", "ы": "y", "ь": " ", "э": "e", "ю": "yu", "я": "ya",
}


def _translit(text):
    out = []
    for ch in text:
        out.append(TRANSLIT.get(ch, ch))
    return "".join(out).lower()


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]", sep, s)
    s = s.lstrip(sep)
    if len(s) > max_len:
        s = s[:max_len]
        if sep in s:
            s = s[: s.rfind(sep)]
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    slug = base
    n = 1
    while slug in existing:
        n += 1
        slug = f"{base}-{n}"
    existing.add(slug)
    return slug
