from slugify import slugify, unique_slug


def test_examples():
    assert slugify("Привет, Мир!") == "privet-mir"
    assert slugify("  Щука и Ёжик  ") == "shchuka-i-ezhik"
    assert slugify("Объявление №5 — съёмка 2026") == "obyavlenie-5-semka-2026"
    assert slugify("Хорошо --- очень!!!") == "khorosho-ochen"
    assert slugify("!!!") == "n-a"
    assert slugify("Цена 100 рублей", sep="_") == "tsena_100_rubley"
    assert slugify("alpha beta gamma", max_len=12) == "alpha-beta"
    assert slugify("alpha beta gamma", max_len=10) == "alpha-beta"
    assert slugify("supercalifragilistic", max_len=5) == "super"
    assert unique_slug("Привет мир", {"privet-mir"}) == "privet-mir-2"
    assert unique_slug("Привет мир", {"privet-mir", "privet-mir-2"}) == "privet-mir-3"
    assert unique_slug("abcdefghij", {"abcdefghij"}, max_len=10) == "abcdefgh-2"


def test_edge_cases():
    # All Cyrillic uppercase and lowercase
    assert slugify("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ") == "abvgdeezhziyklmnoprstufkhtschshshchyeyuya"
    assert slugify("абвгдеёжзийклмнопрстуфхцчшщъыьэюя") == "abvgdeezhziyklmnoprstufkhtschshshchyeyuya"
    assert slugify("ъьЪЬ") == "n-a"
    assert slugify("") == "n-a"
    assert slugify("   😀🚀   ") == "n-a"
    assert slugify("café über 日本語 test") == "caf-ber-test"
    # Truncation boundaries
    assert slugify("alpha beta gamma", max_len=11) == "alpha-beta"
    assert slugify("alpha beta gamma", max_len=9) == "alpha"
    assert slugify("alpha beta gamma", max_len=5) == "alpha"
    assert slugify("alpha beta gamma", max_len=4) == "alph"
    assert slugify("a b c d", max_len=3) == "a-b"
    assert slugify("a b c d", max_len=4) == "a-b"
    # unique_slug does not mutate existing
    existing = {"privet-mir"}
    res = unique_slug("Привет мир", existing)
    assert res == "privet-mir-2"
    assert existing == {"privet-mir"}
    # unique_slug custom sep
    assert unique_slug("Привет мир", {"privet_mir"}, sep="_") == "privet_mir_2"
    # unique_slug trailing sep cleanup after right-trimming
    # "alpha-be" len 8, max_len=8, suffix="-2" len 2 -> limit=6 -> "alpha-" -> "alpha" -> "alpha-2"
    assert unique_slug("alpha be", {"alpha-be"}, max_len=8) == "alpha-2"
    # unique_slug transitioning from -9 to -10
    ex = {"abcdefghij"} | {f"abcdefgh-{i}" for i in range(2, 10)}
    assert unique_slug("abcdefghij", ex, max_len=10) == "abcdefg-10"
    assert len("abcdefg-10") == 10
    # unique_slug when base doesn't collide
    assert unique_slug("hello", {"world"}) == "hello"
    # unique_slug when base already shorter than max_len
    assert unique_slug("alpha beta gamma", {"alpha-beta"}, max_len=12) == "alpha-beta-2"


if __name__ == "__main__":
    test_examples()
    test_edge_cases()
    print("Task 02: ALL TESTS PASSED")
