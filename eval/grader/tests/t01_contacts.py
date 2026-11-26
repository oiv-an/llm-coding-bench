import csv
import os
import subprocess
import sys
import tempfile

from _h import check, eq, fatal, finish, load_module, task_dir

try:
    m = load_module("contacts.py")
except Exception as e:  # noqa: BLE001
    fatal(f"import contacts.py failed: {e}", 1)

N = [
    ("  иван   петров ", "Иван Петров"),
    ("анна-мария сидорова", "Анна-Мария Сидорова"),
    ("ПЕТРОВ\tИВАН", "Петров Иван"),
    ("", ""),
    ("   ", ""),
    ("o'neil", "O'neil"),
    ("ЖАН-ПОЛЬ  бельмондо", "Жан-Поль Бельмондо"),
]
for src, exp in N:
    check(f"name {src!r}", lambda s=src, e=exp: eq(m.normalize_name(s), e))

P = [
    ("8 (916) 123-45-67", "+79161234567"),
    ("+7 916 123 45 67", "+79161234567"),
    ("9161234567", "+79161234567"),
    ("7 495 777-88-99", "+74957778899"),
    ("12345", ""),
    ("+1 202 555 0100", ""),
    ("", ""),
    ("4951234567", ""),
    ("8916123456", ""),
    ("+7 (916) 123-45-678", ""),
    ("9 9 9 0 0 0 0 0 0 1", "+79990000001"),
]
for src, exp in P:
    check(f"phone {src!r}", lambda s=src, e=exp: eq(m.normalize_phone(s), e))

E = [
    ("Ivan.Petrov@Mail.RU", "ivan.petrov@mail.ru"),
    ("  ANNA@EXAMPLE.COM ", "anna@example.com"),
    ("oleg@@mail.ru", ""),
    ("oleg@mail", ""),
    ("bad email@site.ru", ""),
    ("serg@.ru", ""),
    ("boris@company.com.", ""),
    ("@site.ru", ""),
    ("", ""),
    ("a@b.c", "a@b.c"),
    ("a@b@c.ru", ""),
]
for src, exp in E:
    check(f"email {src!r}", lambda s=src, e=exp: eq(m.normalize_email(s), e))


def run_file(content, via_cli=False):
    d = tempfile.mkdtemp()
    src = os.path.join(d, "in.csv")
    dst = os.path.join(d, "out.csv")
    with open(src, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    if via_cli:
        subprocess.run([sys.executable, os.path.join(task_dir(), "contacts.py"), src, dst],
                       check=True, timeout=20, capture_output=True, cwd=d)
    else:
        m.normalize_file(src, dst)
    with open(dst, encoding="utf-8", newline="") as f:
        return f.read()


SAMPLE = open(os.path.join(task_dir(), "data", "contacts.csv"), encoding="utf-8").read()
EXP_SAMPLE = (
    "name,phone,email\n"
    "Анна-Мария Сидорова,+79030001122,anna@example.com\n"
    "Борис,+74957778899,\n"
    "Иван Петров,+79161234567,ivan.petrov@mail.ru\n"
    "Пётр Первый,+79990000001,peter@site.org\n"
    "Сергей,+79121112233,s.serg@yandex.ru\n"
)
check("sample file", lambda: eq(run_file(SAMPLE), EXP_SAMPLE))
check("sample file via CLI", lambda: eq(run_file(SAMPLE, True), EXP_SAMPLE))

# transitive merge: A~B by phone, B~C by email, C~D by phone; first non-empty fields
TRANS = (
    "name,phone,email\n"
    ",+7 900 000 00 01,\n"
    "Второй,89000000001,x@y.ru\n"
    "Третий,+7 900 000 00 09,X@Y.RU\n"
    "Четвёртый,9000000009,z@z.ru\n"
    "отдельный,,solo@a.ru\n"
)
EXP_TRANS = (
    "name,phone,email\n"
    "Второй,+79000000001,x@y.ru\n"
    "Отдельный,,solo@a.ru\n"
)
check("transitive merge", lambda: eq(run_file(TRANS), EXP_TRANS))

# merge that only becomes visible later (union of two existing groups)
LATE = (
    "name,phone,email\n"
    "А,+79000000001,\n"
    "Б,,b@b.ru\n"
    ",+79000000001,b@b.ru\n"
)
check("late union of groups", lambda: eq(run_file(LATE), "name,phone,email\nА,+79000000001,b@b.ru\n"))

QUOTE = (
    "name,phone,email\n"
    "\"смит, джон\",+79000000002,j@s.com\n"
    "\"мария \"\"маша\"\" иванова\",+79000000003,\n"
)
EXP_QUOTE = (
    "name,phone,email\n"
    "\"Мария \"\"маша\"\" Иванова\",+79000000003,\n"
    "\"Смит, Джон\",+79000000002,j@s.com\n"
)
check("csv quoting", lambda: eq(run_file(QUOTE), EXP_QUOTE))

SORT = (
    "name,phone,email\n"
    "Б,+79000000005,\n"
    ",+79000000004,\n"
    "А,,a2@a.ru\n"
    "А,,a1@a.ru\n"
)
EXP_SORT = (
    "name,phone,email\n"
    ",+79000000004,\n"
    "А,,a1@a.ru\n"
    "А,,a2@a.ru\n"
    "Б,+79000000005,\n"
)
check("sorting incl. empty names", lambda: eq(run_file(SORT), EXP_SORT))
check("only header", lambda: eq(run_file("name,phone,email\n"), "name,phone,email\n"))
check("all invalid", lambda: eq(run_file("name,phone,email\nX,1,bad\n"), "name,phone,email\n"))

finish()
