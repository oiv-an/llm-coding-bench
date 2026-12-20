import csv
import sys


def normalize_name(s: str) -> str:
    s = " ".join(s.split())
    if not s:
        return ""
    words = []
    for w in s.split(" "):
        parts = w.split("-")
        parts = [p[:1].upper() + p[1:].lower() if p else p for p in parts]
        words.append("-".join(parts))
    return " ".join(words)


def normalize_phone(s: str) -> str:
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 11 and digits[0] in "78":
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    s = s.strip().lower()
    if not s:
        return ""
    if " " in s or s.count("@") != 1:
        return ""
    local, _, domain = s.partition("@")
    if not local:
        return ""
    if "." not in domain or domain.startswith(".") or domain.endswith("."):
        return ""
    return s


def normalize_file(src: str, dst: str) -> None:
    rows = list(csv.reader(open(src, encoding="utf-8", newline="")))
    if not rows:
        rows = []
    header = rows[0] if rows else []
    data = rows[1:] if rows else []
    norm = []
    for r in data:
        if len(r) < 3:
            continue
        name = normalize_name(r[0])
        phone = normalize_phone(r[1])
        email = normalize_email(r[2])
        if not phone and not email:
            continue
        norm.append({"name": name, "phone": phone, "email": email, "idx": len(norm)})
    parent = list(range(len(norm)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for i in range(len(norm)):
        for j in range(i + 1, len(norm)):
            a, b = norm[i], norm[j]
            if (a["phone"] and a["phone"] == b["phone"]) or (
                a["email"] and a["email"] == b["email"]
            ):
                union(i, j)
    groups = {}
    for i in range(len(norm)):
        groups.setdefault(find(i), []).append(norm[i])
    result = []
    for g in groups.values():
        rec = {}
        for field in ("name", "phone", "email"):
            for m in sorted(g, key=lambda x: x["idx"]):
                if m[field]:
                    rec[field] = m[field]
                    break
        rec.setdefault("name", "")
        rec.setdefault("phone", "")
        rec.setdefault("email", "")
        result.append(rec)
    result.sort(key=lambda r: (r["name"], r["phone"], r["email"]))
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["name", "phone", "email"])
        for r in result:
            w.writerow([r["name"], r["phone"], r["email"]])


if __name__ == "__main__":
    normalize_file(sys.argv[1], sys.argv[2])
