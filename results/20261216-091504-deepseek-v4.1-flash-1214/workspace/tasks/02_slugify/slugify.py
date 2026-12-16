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
        s = s[:-len(sep)]
    return s


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", lambda m: sep, s)
    s = _strip_sep(s, sep)
    if not s:
        return "n-a"
    if len(s) > max_len:
        cut = s[:max_len]
        nxt = s[max_len:]
        if sep and nxt.startswith(sep):
            s = cut
        else:
            pos = cut.rfind(sep) if sep else -1
            if pos != -1:
                s = cut[:pos]
            else:
                s = cut
        s = _strip_sep(s, sep)
    if not s:
        return "n-a"
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        if len(base) + len(suffix) <= max_len:
            candidate = base + suffix
        else:
            allowed = max_len - len(suffix)
            if allowed < 0:
                allowed = 0
            trimmed = _strip_sep(base[:allowed], sep)
            candidate = trimmed + suffix
            if len(candidate) > max_len:
                candidate = candidate[:max_len]
        if candidate not in existing:
            return candidate
        n += 1
