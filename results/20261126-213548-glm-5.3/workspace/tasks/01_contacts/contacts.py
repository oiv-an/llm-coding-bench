import csv
import sys


def normalize_name(s: str) -> str:
    if s is None:
        s = ""
    s = " ".join(s.split())
    return s.title() if s != "" else ""


def normalize_phone(s: str) -> str:
    if s is None:
        s = ""
    digits = "".join(c for c in s if c.isdigit())
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    if s is None:
        s = ""
    s = s.strip().lower()
    if " " in s:
        return ""
    if s.count("@") != 1:
        return ""
    local, domain = s.split("@")
    if local == "" or domain == "":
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
            if phone == "" and email == "":
                continue
            rows.append((name, phone, email))

    n = len(rows)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    # union by phone/email
    phone_index = {}
    email_index = {}
    for i, (name, phone, email) in enumerate(rows):
        if phone:
            if phone in phone_index:
                union(i, phone_index[phone])
            else:
                phone_index[phone] = i
        if email:
            if email in email_index:
                union(i, email_index[email])
            else:
                email_index[email] = i

    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    result = []
    for members in groups.values():
        members_sorted = sorted(members)
        name = ""
        phone = ""
        email = ""
        for i in members_sorted:
            n_, p_, e_ = rows[i]
            if name == "" and n_ != "":
                name = n_
            if phone == "" and p_ != "":
                phone = p_
            if email == "" and e_ != "":
                email = e_
        result.append((name, phone, email))

    result.sort(key=lambda x: (x[0], x[1], x[2]))

    with open(dst, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        for r in result:
            writer.writerow(r)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: python3 contacts.py input.csv output.csv")
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])