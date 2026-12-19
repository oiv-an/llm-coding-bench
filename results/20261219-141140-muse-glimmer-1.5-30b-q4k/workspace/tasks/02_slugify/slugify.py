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
    s = s.strip(sep) if sep else s
    if len(s) > max_len:
        cut = s[:max_len]
        if len(s) > max_len and s[max_len] == sep:
            s = cut
        elif sep in cut:
            s = cut[: cut.rfind(sep)]
        else:
            s = cut
        if sep:
            s = s.rstrip(sep)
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
        candidate_base = base
        if len(candidate_base) + len(suffix) > max_len:
            keep = max_len - len(suffix)
            if keep < 0:
                keep = 0
            candidate_base = candidate_base[:keep]
            if sep:
                candidate_base = candidate_base.rstrip(sep)
        slug = f"{candidate_base}{suffix}"
        if slug not in existing:
            return slug
        n += 1
