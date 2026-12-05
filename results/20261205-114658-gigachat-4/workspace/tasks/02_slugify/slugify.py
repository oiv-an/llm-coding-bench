import re

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}

UPPER = {k.upper(): v for k, v in TRANSLIT.items()}
TRANSLIT.update(UPPER)


def _translit(text: str) -> str:
    out = []
    for ch in text:
        out.append(TRANSLIT.get(ch, ch))
    return "".join(out).lower()


def slugify(text: str, max_len: int = 50, sep: str = "-") -> str:
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", sep, s)
    s = s.strip(sep)
    if len(s) > max_len:
        head = s[:max_len]
        if len(s) > max_len and s[max_len] != sep:
            idx = head.rfind(sep)
            if idx != -1:
                s = head[:idx]
            else:
                s = head
        else:
            s = head
        s = s.rstrip(sep)
    if not s:
        return "n-a"
    return s


def unique_slug(text: str, existing: set, max_len: int = 50, sep: str = "-") -> str:
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        if len(base) + len(suffix) <= max_len:
            candidate = base + suffix
        else:
            trimmed_len = max_len - len(suffix)
            trimmed = base[:trimmed_len].rstrip(sep)
            candidate = trimmed + suffix
        if candidate not in existing:
            return candidate
        n += 1
