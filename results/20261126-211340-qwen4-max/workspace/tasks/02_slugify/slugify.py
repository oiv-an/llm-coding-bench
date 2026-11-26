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
    for ch in text.lower():
        out.append(TRANSLIT.get(ch, ch))
    return "".join(out)


def _strip_sep(s, sep):
    if not sep:
        return s
    while s.startswith(sep):
        s = s[len(sep):]
    while s.endswith(sep):
        s = s[: -len(sep)]
    return s


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", lambda m: sep, s)
    s = _strip_sep(s, sep)
    if len(s) > max_len:
        cut = s[:max_len]
        rest = s[max_len:]
        if rest and not rest.startswith(sep):
            pos = cut.rfind(sep)
            if pos != -1:
                cut = cut[:pos]
        s = _strip_sep(cut, sep)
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
        stem = base[:room] if room > 0 else ""
        stem = _strip_sep(stem, sep)
        slug = f"{stem}{suffix}"
        if slug not in existing:
            return slug
