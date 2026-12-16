import csv
import sys


def normalize_name(s: str) -> str:
    s = " ".join(s.split())
    if not s:
        return ""

    def cap_part(part: str) -> str:
        if not part:
            return part
        return part[0].upper() + part[1:].lower()

    words = []
    for word in s.split(" "):
        parts = word.split("-")
        words.append("-".join(cap_part(p) for p in parts))
    return " ".join(words)


def normalize_phone(s: str) -> str:
    digits = "".join(ch for ch in s if "0" <= ch <= "9")
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[-10:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    s = s.strip().lower()
    if not s or any(ch.isspace() for ch in s):
        return ""
    if s.count("@") != 1:
        return ""
    local, domain = s.split("@")
    if not local:
        return ""
    if "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return s


def normalize_file(src: str, dst: str) -> None:
    records = []
    with open(src, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = normalize_name(row.get("name") or "")
            phone = normalize_phone(row.get("phone") or "")
            email = normalize_email(row.get("email") or "")
            if not phone and not email:
                continue
            records.append({"name": name, "phone": phone, "email": email, "idx": len(records)})

    parent = list(range(len(records)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    by_phone = {}
    by_email = {}
    for i, rec in enumerate(records):
        if rec["phone"]:
            if rec["phone"] in by_phone:
                union(i, by_phone[rec["phone"]])
            else:
                by_phone[rec["phone"]] = i
        if rec["email"]:
            if rec["email"] in by_email:
                union(i, by_email[rec["email"]])
            else:
                by_email[rec["email"]] = i

    groups = {}
    for i in range(len(records)):
        groups.setdefault(find(i), []).append(records[i])

    result = []
    for members in groups.values():
        members.sort(key=lambda r: r["idx"])
        merged = {"name": "", "phone": "", "email": ""}
        for field in ("name", "phone", "email"):
            for rec in members:
                if rec[field]:
                    merged[field] = rec[field]
                    break
        result.append(merged)

    result.sort(key=lambda r: (r["name"], r["phone"], r["email"]))

    with open(dst, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        for rec in result:
            writer.writerow([rec["name"], rec["phone"], rec["email"]])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 contacts.py input.csv output.csv", file=sys.stderr)
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])
