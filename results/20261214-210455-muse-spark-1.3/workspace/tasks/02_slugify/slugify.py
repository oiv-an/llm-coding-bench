import re

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _translit(text):
    text = text.lower()
    out = []
    for ch in text:
        out.append(TRANSLIT.get(ch, ch))
    return "".join(out)


def _truncate(s, max_len, sep):
    """Cut s to fit max_len without splitting a word."""
    if len(s) <= max_len:
        return s
    prefix = s[:max_len]
    # next char exists because len(s) > max_len
    next_char = s[max_len]
    if next_char == sep:
        return prefix.rstrip(sep)
    idx = prefix.rfind(sep)
    if idx != -1:
        return prefix[:idx]
    return prefix


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", sep, s)
    s = s.strip(sep)
    s = _truncate(s, max_len, sep)
    s = s.strip(sep)
    if not s:
        return "n-a"
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 1
    while True:
        n += 1
        suffix = f"{sep}{n}"
        room = max_len - len(suffix)
        if room < 0:
            cut = base[: max(len(base) + room, 0)]
        else:
            cut = base[:room]
        candidate = cut.rstrip(sep) + suffix
        if candidate not in existing:
            return candidate
