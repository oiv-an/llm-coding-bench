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
        chunk = s[:max_len]
        next_char = s[max_len] if max_len < len(s) else ""
        if next_char == "" or next_char == sep:
            s = chunk
        else:
            idx = chunk.rfind(sep)
            if idx == -1:
                s = chunk
            else:
                s = chunk[:idx]
        s = s.rstrip(sep) if len(sep) == 1 else s
        # general trailing sep removal
        while s.endswith(sep) and len(s) >= len(sep):
            s = s[:-len(sep)] if len(s) > len(sep) else ""
            if s == "":
                break
    if s == "":
        return "n-a"
    return s


def unique_slug(text, existing, max_len=50, sep="-"):
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = sep + str(n)
        if len(base) + len(suffix) <= max_len:
            candidate = base + suffix
        else:
            needed = len(base) + len(suffix) - max_len
            newbase = base[:-needed] if needed < len(base) else ""
            if newbase.endswith(sep):
                newbase = newbase[:-len(sep)]
            candidate = newbase + suffix
        if candidate not in existing:
            return candidate
        n += 1
