from slugify import slugify, unique_slug

cases = [
    (slugify("Привет, Мир!"), "privet-mir"),
    (slugify("  Щука и Ёжик  "), "shchuka-i-ezhik"),
    (slugify("Объявление №5 — съёмка 2026"), "obyavlenie-5-semka-2026"),
    (slugify("Хорошо --- очень!!!"), "khorosho-ochen"),
    (slugify("!!!"), "n-a"),
    (slugify("Цена 100 рублей", sep="_"), "tsena_100_rubley"),
    (slugify("alpha beta gamma", max_len=12), "alpha-beta"),
    (slugify("alpha beta gamma", max_len=10), "alpha-beta"),
    (slugify("supercalifragilistic", max_len=5), "super"),
    (slugify("ab cdefgh", max_len=5), "ab"),
    (slugify("abc defgh", max_len=4), "abc"),
    (unique_slug("Привет мир", {"privet-mir"}), "privet-mir-2"),
    (unique_slug("Привет мир", {"privet-mir", "privet-mir-2"}), "privet-mir-3"),
    (unique_slug("abcdefghij", {"abcdefghij"}, max_len=10), "abcdefgh-2"),
    (unique_slug("abcdefg ij", {"abcdefg-ij"}, max_len=10), "abcdefg-2"),
    (unique_slug("a b", {"a_b"}, sep="_"), "a_b_2"),
]
ex = {"x"}
unique_slug("x", ex)
assert ex == {"x"}
bad = 0
for i, (got, exp) in enumerate(cases):
    if got != exp:
        bad += 1
        print("FAIL", i, repr(got), repr(exp))
print("ok" if not bad else f"{bad} failed")
