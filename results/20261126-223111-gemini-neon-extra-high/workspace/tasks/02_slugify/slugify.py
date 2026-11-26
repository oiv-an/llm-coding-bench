import re

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _translit(text: str) -> str:
    return "".join(TRANSLIT.get(ch, ch) for ch in text.lower())


def _strip_sep(s: str, sep: str) -> str:
    if not sep:
        return s
    while s.startswith(sep):
        s = s[len(sep):]
    while s.endswith(sep):
        s = s[:-len(sep)]
    return s


def _rstrip_sep(s: str, sep: str) -> str:
    if not sep:
        return s
    while s.endswith(sep):
        s = s[:-len(sep)]
    return s


def slugify(text: str, max_len: int = 50, sep: str = "-") -> str:
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", lambda _: sep, s)
    s = _strip_sep(s, sep)
    if len(s) > max_len:
        if max_len <= 0:
            s = ""
        elif sep and s[max_len:].startswith(sep):
            s = s[:max_len]
        else:
            cut = s[:max_len]
            if sep and sep in cut:
                cut = cut[: cut.rfind(sep)]
            s = cut
        s = _rstrip_sep(s, sep)
    return s if s else "n-a"


def unique_slug(text: str, existing: set, max_len: int = 50, sep: str = "-") -> str:
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        if len(base) + len(suffix) <= max_len:
            candidate = f"{base}{suffix}"
        else:
            limit = max(0, max_len - len(suffix))
            trimmed = _rstrip_sep(base[:limit], sep)
            candidate = f"{trimmed}{suffix}"
        if candidate not in existing:
            return candidate
        n += 1
