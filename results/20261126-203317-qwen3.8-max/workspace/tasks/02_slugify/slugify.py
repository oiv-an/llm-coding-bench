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


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", sep, s)
    s = s.strip(sep)
    if len(s) > max_len:
        candidate = s[:max_len]
        # next char after cut
        if max_len < len(s) and s[max_len] != sep:
            # need cut to last sep within
            idx = candidate.rfind(sep)
            if idx != -1:
                candidate = candidate[:idx]
            # else keep candidate
        candidate = candidate.rstrip(sep)
        s = candidate
    if s == "":
        s = "n-a"
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        if len(base) + len(suffix) <= max_len:
            cb = base
        else:
            need = len(base) + len(suffix) - max_len
            cb = base[:len(base) - need].rstrip(sep)
        candidate = cb + suffix
        if candidate not in existing:
            return candidate
        n += 1
