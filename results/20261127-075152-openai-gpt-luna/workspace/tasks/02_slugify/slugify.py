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


def _clean_separators(text, sep):
    escaped = re.escape(sep)
    text = re.sub(rf"{escaped}+", sep, text)
    return text.strip(sep)


def slugify(text: str, max_len: int = 50, sep: str = "-") -> str:
    if not sep:
        raise ValueError("sep must not be empty")
    s = _translit(text)
    s = re.sub(r"[^a-z0-9]+", sep, s)
    s = _clean_separators(s, sep)
    if len(s) > max_len:
        prefix = s[:max_len]
        if len(s) == max_len or s[max_len] == sep:
            s = prefix.rstrip(sep)
        elif sep in prefix:
            s = prefix[:prefix.rfind(sep)]
        else:
            s = prefix
    return _clean_separators(s, sep) or "n-a"


def unique_slug(text: str, existing: set, max_len: int = 50, sep: str = "-") -> str:
    base = slugify(text, max_len, sep)
    if base not in existing:
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        stem = base[:max(0, max_len - len(suffix))].rstrip(sep)
        candidate = f"{stem}{suffix}"
        if candidate not in existing:
            return candidate
        n += 1
