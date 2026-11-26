from _h import check, eq, fatal, finish, load_module

try:
    m = load_module("slugify.py", "slugify_under_test")
except Exception as e:  # noqa: BLE001
    fatal(f"import slugify.py failed: {e}", 1)

S = [
    (("Привет, Мир!",), {}, "privet-mir"),
    (("  Щука и Ёжик  ",), {}, "shchuka-i-ezhik"),
    (("Объявление №5 — съёмка 2026",), {}, "obyavlenie-5-semka-2026"),
    (("Хорошо --- очень!!!",), {}, "khorosho-ochen"),
    (("!!!",), {}, "n-a"),
    (("",), {}, "n-a"),
    (("Цена 100 рублей",), {"sep": "_"}, "tsena_100_rubley"),
    (("alpha beta gamma",), {"max_len": 12}, "alpha-beta"),
    (("alpha beta gamma",), {"max_len": 10}, "alpha-beta"),
    (("alpha beta gamma",), {"max_len": 11}, "alpha-beta"),
    (("alpha beta gamma",), {"max_len": 16}, "alpha-beta-gamma"),
    (("supercalifragilistic",), {"max_len": 5}, "super"),
    (("ЩЁЛКОВО ЦЕНТР",), {}, "shchelkovo-tsentr"),
    (("Подъезд",), {}, "podezd"),
    (("Мышь Ёж",), {}, "mysh-ezh"),
    (("Hello World 2026",), {}, "hello-world-2026"),
    (("ÄÖÜ straße",), {}, "stra-e"),
    (("--a--b--",), {}, "a-b"),
    (("😀 эмодзи 😀",), {}, "emodzi"),
    (("ab cd",), {"max_len": 4}, "ab"),
    (("a b c d e",), {"max_len": 3, "sep": "_"}, "a_b"),
    (("Юла Яблоко",), {"sep": "."}, "yula.yabloko"),
]
for args, kw, exp in S:
    check(f"slugify {args} {kw}", lambda a=args, k=kw, e=exp: eq(m.slugify(*a, **k), e))

U = [
    (("Привет мир", {"privet-mir"}), {}, "privet-mir-2"),
    (("Привет мир", {"privet-mir", "privet-mir-2"}), {}, "privet-mir-3"),
    (("Привет мир", set()), {}, "privet-mir"),
    (("abcdefghij", {"abcdefghij"}), {"max_len": 10}, "abcdefgh-2"),
    (("abc def", {"abc_def"}), {"sep": "_"}, "abc_def_2"),
    (("abcdefg hij", {"abcdefg"}), {"max_len": 9}, "abcdefg-2"),
    (("abcdefgh ij", {"abcdefgh"}), {"max_len": 9}, "abcdefg-2"),
    (("abcdef gh", {"abcdef-gh"}), {"max_len": 9}, "abcdef-2"),
]
for args, kw, exp in U:
    check(f"unique_slug {args} {kw}", lambda a=args, k=kw, e=exp: eq(m.unique_slug(*a, **k), e))


def _many():
    ex = {"x"} | {f"x-{i}" for i in range(2, 12)}
    return eq(m.unique_slug("x", ex, max_len=4), "x-12")


check("unique_slug suffix growth", _many)


def _no_mutate():
    ex = {"privet-mir"}
    m.unique_slug("Привет мир", ex)
    return eq(ex, {"privet-mir"})


check("unique_slug does not mutate existing", _no_mutate)
finish()
