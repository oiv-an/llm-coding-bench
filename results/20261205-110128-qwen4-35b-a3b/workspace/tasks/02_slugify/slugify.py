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
    for ch in text:
        out.append(TRANSLIT.get(ch.lower(), TRANSLIT.get(ch.upper(), ch)))
    return "".join(out).lower()


def slugify(text, max_len=50, sep="-"):
    s = re.sub(r"[^a-z0-9]+", sep, _translit(text))
    s = s.strip(sep)
    if len(s) > max_len:
        head = s[:max_len]
        rest = s[max_len:]
        # Ready result when the cut falls on a separator or at the very end.
        if not rest or head[-1] == sep or rest[0] == sep:
            pass
        elif sep in head:
            head = head[: head.rfind(sep)]
        else:
            head = head  # single long word — hard cut at max_len
        s = head.rstrip(sep)
    return s if s else "n-a"


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        candidate = base + suffix
        if candidate not in existing:
            # Trim the base so that the result fits into max_len.
            cut = max_len - len(suffix)
            trimmed = (base[:cut] if cut >= 0 else "").rstrip(sep)
            result = trimmed + suffix
            if result not in existing:
                return result
        n += 1
