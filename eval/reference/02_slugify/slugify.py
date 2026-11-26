import re

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _translit(text):
    return "".join(TRANSLIT.get(ch, ch) for ch in text.lower())


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", sep, s)
    s = s.strip(sep)
    if len(s) > max_len:
        head = s[:max_len]
        if s[max_len:max_len + len(sep)] == sep:
            s = head
        elif sep in head:
            s = head[: head.rfind(sep)]
        else:
            s = head
        s = s.rstrip(sep)
    return s or "n-a"


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        b = base
        if len(b) + len(suffix) > max_len:
            b = b[: max_len - len(suffix)].rstrip(sep)
        slug = b + suffix
        if slug not in existing:
            return slug
        n += 1
