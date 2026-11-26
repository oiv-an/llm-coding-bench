"""Contacts normalization and deduplication."""
import csv
import sys

ASCII_DIGITS = "0123456789"


def _cap(part: str) -> str:
    if not part:
        return part
    return part[0].upper() + part[1:].lower()


def normalize_name(s: str) -> str:
    if s is None:
        return ""
    words = s.split()
    return " ".join("-".join(_cap(p) for p in w.split("-")) for w in words)


def normalize_phone(s: str) -> str:
    if s is None:
        return ""
    digits = "".join(c for c in s if c in ASCII_DIGITS)
    if len(digits) == 11 and digits[0] in "78":
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    if s is None:
        return ""
    e = s.strip().lower()
    if e.count("@") != 1:
        return ""
    if any(c.isspace() for c in e):
        return ""
    local, domain = e.split("@")
    if not local:
        return ""
    if "." not in domain or domain.startswith(".") or domain.endswith("."):
        return ""
    return e


def _dedupe(records):
    """records: list of (name, phone, email) normalized, in input order."""
    n = len(records)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    by_phone = {}
    by_email = {}
    for i, (_, phone, email) in enumerate(records):
        if phone:
            if phone in by_phone:
                union(i, by_phone[phone])
            else:
                by_phone[phone] = i
        if email:
            if email in by_email:
                union(i, by_email[email])
            else:
                by_email[email] = i

    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    result = []
    for idxs in groups.values():
        idxs.sort()
        merged = []
        for field in range(3):
            val = ""
            for i in idxs:
                if records[i][field]:
                    val = records[i][field]
                    break
            merged.append(val)
        result.append(tuple(merged))
    result.sort()
    return result


def normalize_file(src: str, dst: str) -> None:
    records = []
    with open(src, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        idx = {"name": 0, "phone": 1, "email": 2}
        if header:
            low = [h.strip().lower() for h in header]
            if all(k in low for k in idx):
                idx = {k: low.index(k) for k in idx}
        for row in reader:
            if not row or all(not c.strip() for c in row):
                continue

            def get(k):
                i = idx[k]
                return row[i] if i < len(row) else ""

            name = normalize_name(get("name"))
            phone = normalize_phone(get("phone"))
            email = normalize_email(get("email"))
            if not phone and not email:
                continue
            records.append((name, phone, email))

    merged = _dedupe(records)
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["name", "phone", "email"])
        for r in merged:
            w.writerow(r)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: python3 contacts.py input.csv output.csv", file=sys.stderr)
        return 2
    normalize_file(argv[0], argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
