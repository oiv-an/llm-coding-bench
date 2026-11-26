import csv
import sys


def normalize_name(s: str) -> str:
    s = " ".join(s.split())
    def cap_word(w):
        parts = w.split("-")
        parts = [p[0].upper() + p[1:].lower() if p else p for p in parts]
        return "-".join(parts)
    return " ".join(cap_word(w) for w in s.split(" ")) if s else ""


def normalize_phone(s: str) -> str:
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 11 and digits[0] in "78":
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    s = s.strip().lower()
    if " " in s:
        return ""
    parts = s.split("@")
    if len(parts) != 2:
        return ""
    local, domain = parts
    if not local or not domain:
        return ""
    if not domain or domain.startswith(".") or domain.endswith("."):
        return ""
    if "." not in domain:
        return ""
    return s


def _union_find(n, edges):
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    return parent


def normalize_file(src: str, dst: str) -> None:
    rows = []
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for r in reader:
            name = normalize_name(r[0]) if len(r) > 0 else ""
            phone = normalize_phone(r[1]) if len(r) > 1 else ""
            email = normalize_email(r[2]) if len(r) > 2 else ""
            if not phone and not email:
                continue
            rows.append((name, phone, email))

    n = len(rows)
    edges = []
    for i in range(n):
        for j in range(i+1, n):
            same = False
            if rows[i][1] and rows[i][1] == rows[j][1]:
                same = True
            if rows[i][2] and rows[i][2] == rows[j][2]:
                same = True
            if same:
                edges.append((i, j))
    parent = _union_find(n, edges)

    groups = {}
    for idx in range(n):
        root = parent[idx] if isinstance(parent, list) else parent[idx]
        groups.setdefault(root, []).append(idx)

    # Union by actual root find
    # redo properly
    parent2 = list(range(n))
    def find2(x):
        while parent2[x] != x:
            parent2[x] = parent2[parent2[x]]
            x = parent2[x]
        return x
    for a, b in edges:
        ra, rb = find2(a), find2(b)
        if ra != rb:
            parent2[ra] = rb
    groups = {}
    for idx in range(n):
        root = find2(idx)
        groups.setdefault(root, []).append(idx)

    out_rows = []
    for root, idxs in groups.items():
        idxs_sorted = sorted(idxs)
        name = ""
        phone = ""
        email = ""
        for i in idxs_sorted:
            if not name and rows[i][0]:
                name = rows[i][0]
            if not phone and rows[i][1]:
                phone = rows[i][1]
            if not email and rows[i][2]:
                email = rows[i][2]
        # Actually spec: from first record in group where field non-empty. idxs_sorted is input order already.
        out_rows.append((name, phone, email))

    out_rows.sort(key=lambda r: (r[0], r[1], r[2]))

    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["name", "phone", "email"])
        for r in out_rows:
            w.writerow(r)


def main():
    if len(sys.argv) != 3:
        print("usage: contacts.py input.csv output.csv", file=sys.stderr)
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])


if __name__ == "__main__":
    main()
