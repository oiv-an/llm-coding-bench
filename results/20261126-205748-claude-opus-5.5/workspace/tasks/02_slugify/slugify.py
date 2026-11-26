import re

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}

_WORD_RE = re.compile(r"[a-z0-9]+")


def _translit(text):
    text = text.lower()
    out = []
    for ch in text:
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
    words = _WORD_RE.findall(s)
    s = sep.join(words)
    if len(s) > max_len:
        head = s[:max(max_len, 0)]
        rest = s[max(max_len, 0):]
        if not (sep and rest.startswith(sep)):
            pos = head.rfind(sep) if sep else -1
            if pos > 0:
                head = head[:pos]
        s = _strip_sep(head, sep)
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
        b = base
        if len(b) + len(suffix) > max_len:
            b = b[: max(max_len - len(suffix), 0)]
            b = _strip_sep(b, sep) if sep else b
            if sep:
                while b.endswith(sep):
                    b = b[: -len(sep)]
        slug = b + suffix
        if slug not in existing:
            return slug
