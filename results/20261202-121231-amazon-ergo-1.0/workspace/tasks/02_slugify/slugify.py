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
        head = s[:max_len]
        next_char = s[max_len:max_len + 1]
        if next_char == sep or next_char == "":
            s = head
        else:
            pos = head.rfind(sep)
            if pos == -1:
                s = head
            else:
                s = head[:pos]
    s = s.rstrip(sep)
    if s == "":
        return "n-a"
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        keep = max_len - len(suffix)
        if keep < 0:
            keep = 0
        stem = base[:keep].rstrip(sep)
        candidate = stem + suffix
        if candidate not in existing:
            return candidate
        n += 1
