import os
import subprocess
import sys
import tempfile
from contacts import normalize_email, normalize_file, normalize_name, normalize_phone


def test_normalize_name():
    assert normalize_name("  иван   петров ") == "Иван Петров"
    assert normalize_name("анна-мария сидорова") == "Анна-Мария Сидорова"
    assert normalize_name("ПЕТРОВ, ИВАН") == "Петров, Иван"
    assert normalize_name("  \t\n  ") == ""
    assert normalize_name("") == ""
    assert normalize_name("ЖАН-ЛЮК\tДЕ\nЛА-КРУА") == "Жан-Люк Де Ла-Круа"
    assert normalize_name("пётр-ёжик") == "Пётр-Ёжик"


def test_normalize_phone():
    assert normalize_phone("8 (916) 123-45-67") == "+79161234567"
    assert normalize_phone("+7 916 123 45 67") == "+79161234567"
    assert normalize_phone("9161234567") == "+79161234567"
    assert normalize_phone("7 495 777-88-99") == "+74957778899"
    assert normalize_phone("4957778899") == ""
    assert normalize_phone("+1 202 555 0100") == ""
    assert normalize_phone("12345") == ""
    assert normalize_phone("") == ""
    assert normalize_phone("916123456789") == ""


def test_normalize_email():
    assert normalize_email("  Ivan.Petrov@Mail.RU ") == "ivan.petrov@mail.ru"
    assert normalize_email("a@b.c") == "a@b.c"
    assert normalize_email("a@sub.domain.co.uk") == "a@sub.domain.co.uk"
    assert normalize_email("oleg@@mail.ru") == ""
    assert normalize_email("oleg@mail") == ""
    assert normalize_email("bad email@site.ru") == ""
    assert normalize_email("bad\temail@site.ru") == ""
    assert normalize_email("@mail.ru") == ""
    assert normalize_email("serg@.ru") == ""
    assert normalize_email("boris@company.com.") == ""
    assert normalize_email("user@bad..domain.ru") == ""
    assert normalize_email("") == ""


def test_sample_file_and_cli():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(base_dir, "data", "contacts.csv")
    with tempfile.TemporaryDirectory() as tmp:
        dst = os.path.join(tmp, "out.csv")
        res = subprocess.run(
            [sys.executable, os.path.join(base_dir, "contacts.py"), src, dst],
            capture_output=True,
            text=True,
            check=True,
        )
        assert res.returncode == 0
        with open(dst, "r", encoding="utf-8", newline="") as f:
            content = f.read()
        expected = (
            "name,phone,email\n"
            "Анна-Мария Сидорова,+79030001122,anna@example.com\n"
            "Борис,+74957778899,\n"
            "Иван Петров,+79161234567,ivan.petrov@mail.ru\n"
            "Пётр Первый,+79990000001,peter@site.org\n"
            "Сергей,+79121112233,s.serg@yandex.ru\n"
        )
        assert content == expected, f"Got:\n{content!r}\nExpected:\n{expected!r}"


def test_transitivity_and_field_order():
    csv_input = (
        "name,phone,email\n"
        ",8-900-111-11-11,\n"
        ",9001111111,a@ex.ru\n"
        "\"Иванов, Иван\",+7 900 222 22 22,a@ex.ru\n"
        "Другое Имя,8(900)222-22-22,b@ex.ru\n"
        "Третье Имя,,b@ex.ru\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.csv")
        dst = os.path.join(tmp, "out.csv")
        with open(src, "w", encoding="utf-8", newline="") as f:
            f.write(csv_input)
        normalize_file(src, dst)
        with open(dst, "r", encoding="utf-8", newline="") as f:
            content = f.read()
        expected = (
            "name,phone,email\n"
            '"Иванов, Иван",+79001111111,a@ex.ru\n'
        )
        assert content == expected, f"Got:\n{content!r}"


def test_empty_input():
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.csv")
        dst = os.path.join(tmp, "out.csv")
        with open(src, "w", encoding="utf-8", newline="") as f:
            f.write("name,phone,email\n")
        normalize_file(src, dst)
        with open(dst, "r", encoding="utf-8", newline="") as f:
            assert f.read() == "name,phone,email\n"


if __name__ == "__main__":
    test_normalize_name()
    test_normalize_phone()
    test_normalize_email()
    test_sample_file_and_cli()
    test_transitivity_and_field_order()
    test_empty_input()
    print("Task 01: ALL TESTS PASSED")
