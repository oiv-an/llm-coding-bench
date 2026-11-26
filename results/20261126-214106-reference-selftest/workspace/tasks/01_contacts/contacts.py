import csv
import re
import sys


def _cap(word):
    return "-".join(p[:1].upper() + p[1:].lower() for p in word.split("-"))


def normalize_name(s):
    return " ".join(_cap(w) for w in (s or "").split())


def normalize_phone(s):
    d = re.sub(r"\D", "", s or "")
    if len(d) == 11 and d[0] in "78":
        return "+7" + d[1:]
    if len(d) == 10 and d[0] == "9":
        return "+7" + d
    return ""


def normalize_email(s):
    e = (s or "").strip().lower()
    if e.count("@") != 1 or any(c.isspace() for c in e):
        return ""
    local, domain = e.split("@")
    if not local or "." not in domain or domain.startswith(".") or domain.endswith("."):
        return ""
    return e


def dedupe(rows):
    recs = []
    for r in rows:
        rec = {
            "name": normalize_name(r.get("name", "")),
            "phone": normalize_phone(r.get("phone", "")),
            "email": normalize_email(r.get("email", "")),
        }
        if rec["phone"] or rec["email"]:
            recs.append(rec)
    parent = list(range(len(recs)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    seen = {}
    for i, r in enumerate(recs):
        for key in (("p", r["phone"]), ("e", r["email"])):
            if not key[1]:
                continue
            if key in seen:
                a, b = find(seen[key]), find(i)
                if a != b:
                    parent[max(a, b)] = min(a, b)
            else:
                seen[key] = i
    groups = {}
    for i in range(len(recs)):
        groups.setdefault(find(i), []).append(i)
    out = []
    for idx in groups.values():
        idx.sort()
        m = {}
        for f in ("name", "phone", "email"):
            m[f] = next((recs[i][f] for i in idx if recs[i][f]), "")
        out.append(m)
    out.sort(key=lambda r: (r["name"], r["phone"], r["email"]))
    return out


def normalize_file(src, dst):
    with open(src, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out = dedupe(rows)
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["name", "phone", "email"])
        for r in out:
            w.writerow([r["name"], r["phone"], r["email"]])


if __name__ == "__main__":
    normalize_file(sys.argv[1], sys.argv[2])
