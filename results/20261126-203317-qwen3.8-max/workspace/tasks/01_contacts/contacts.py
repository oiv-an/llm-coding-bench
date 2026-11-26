import csv
import sys


def normalize_name(s: str) -> str:
    s = " ".join(s.strip().split())
    if not s:
        return ""
    out_words = []
    for word in s.split(" "):
        parts = word.split("-")
        new_parts = []
        for part in parts:
            if not part:
                new_parts.append(part)
            else:
                new_parts.append(part[0].upper() + part[1:].lower())
        out_words.append("-".join(new_parts))
    return " ".join(out_words)


def normalize_phone(s: str) -> str:
    digits = "".join(c for c in s if c.isdigit())
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    s = s.strip().lower()
    if not s:
        return ""
    if s.count("@") != 1:
        return ""
    local, domain = s.split("@")
    if not local or " " in s:
        return ""
    if " " in local or " " in domain:
        return ""
    if "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return s


def normalize_file(src: str, dst: str) -> None:
    rows = []
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for r in reader:
            # pad
            while len(r) < 3:
                r.append("")
            name = normalize_name(r[0])
            phone = normalize_phone(r[1])
            email = normalize_email(r[2])
            if not phone and not email:
                continue
            rows.append((name, phone, email))

    parent = list(range(len(rows)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    # phone/email indexes
    phone_to_idx = {}
    email_to_idx = {}
    for i, (_, phone, email) in enumerate(rows):
        if phone:
            if phone in phone_to_idx:
                union(i, phone_to_idx[phone])
            else:
                phone_to_idx[phone] = i
        if email:
            if email in email_to_idx:
                union(i, email_to_idx[email])
            else:
                email_to_idx[email] = i

    # group by root, preserve input order
    groups = {}
    for i in range(len(rows)):
        root = find(i)
        groups.setdefault(root, []).append(i)

    merged = []
    for indices in groups.values():
        name = ""
        phone = ""
        email = ""
        for i in indices:
            n, p, e = rows[i]
            if not name and n:
                name = n
            if not phone and p:
                phone = p
            if not email and e:
                email = e
            # Actually spec: first in group where field nonempty, so break per field handled by above since first nonempty sets and stays
        # But above checks not name; if first nonempty sets, later won't overwrite due to condition. Good.
        merged.append((name, phone, email))

    merged.sort(key=lambda x: (x[0], x[1], x[2]))

    with open(dst, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        for row in merged:
            writer.writerow(row)


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        normalize_file(sys.argv[1], sys.argv[2])