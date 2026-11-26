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


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", sep, s)
    s = s.strip(sep)
    if not s:
        return "n-a"
    if len(s) > max_len:
        cut = s[:max_len]
        if len(s) > max_len and s[max_len] != sep and sep in cut:
            cut = cut[: cut.rfind(sep)]
        cut = cut.rstrip(sep)
        s = cut
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    slug = base
    n = 1
    while slug in existing:
        n += 1
        suffix = f"{sep}{n}"
        avail = max_len - len(suffix)
        cut = base[:max(0, avail)].rstrip(sep)
        slug = cut + suffix
    return slug
