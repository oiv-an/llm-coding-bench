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
        lc = ch.lower()
        if lc in TRANSLIT:
            out.append(TRANSLIT[lc])
        else:
            out.append(lc)
    return "".join(out)


def slugify(text, max_len=50, sep="-"):
    s = _translit(text)
    # Build: allowed a-z 0-9 stay, other chars -> separator (collapsed)
    res = []
    buf = ""
    for ch in s:
        if ("a" <= ch <= "z") or ("0" <= ch <= "9"):
            buf += ch
        else:
            if buf:
                res.append(buf)
                buf = ""
    if buf:
        res.append(buf)
    s = sep.join(res)
    s = s.strip(sep)
    # collapse multiple separators just in case (sep multi-char safe-ish)
    while sep + sep in s:
        s = s.replace(sep + sep, sep)
    s = s.strip(sep)

    if len(s) > max_len:
        chunk = s[:max_len]
        if max_len >= len(s):
            s = chunk
        elif s[max_len] == sep[0] and (len(sep) == 1):
            s = chunk
        else:
            idx = chunk.rfind(sep)
            if idx == -1:
                s = chunk
            else:
                s = chunk[:idx]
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
        # trim base if needed
        if len(base) + len(suffix) <= max_len:
            cand_base = base
        else:
            need = len(base) + len(suffix) - max_len
            cand_base = base[:-need] if need <= len(base) else ""
            cand_base = cand_base.rstrip(sep)
            # if still too long, hard trim
            while len(cand_base) + len(suffix) > max_len and cand_base:
                cand_base = cand_base[:-1].rstrip(sep)
        slug = cand_base + suffix
        if slug not in existing:
            return slug
        n += 1
