import importlib.util
import sys

spec = importlib.util.spec_from_file_location('slugify', 'tasks/02_slugify/slugify.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def run_tests():
    examples = [
        ("Привет, Мир!", "privet-mir"),
        ("  Щука и Ёжик  ", "shchuka-i-ezhik"),
        ("Объявление №5 — съёмка 2026", "obyavlenie-5-semka-2026"),
        ("Хорошо --- очень!!!", "khorosho-ochen"),
        ("!!!", "n-a"),
        ("Цена 100 рублей", "tsena_100_rubley", {"sep": "_"}),
        ("alpha beta gamma", "alpha-beta", {"max_len": 12}),
        ("alpha beta gamma", "alpha-beta", {"max_len": 10}),
        ("supercalifragilistic", "super", {"max_len": 5}),
    ]
    for ex in examples:
        text = ex[0]
        expected = ex[1]
        kwargs = {}
        if len(ex) > 2:
            kwargs = ex[2]
        result = mod.slugify(text, **kwargs)
        status = 'OK' if result == expected else f'FAIL (got {result})'
        print(f'[{status}] {text!r} -> {result!r}, expected {expected!r}')
    # unique_slug tests
    print('unique_slug tests:')
    print(mod.unique_slug('Привет мир', {'privet-mir'}))  # -> privet-mir-2
    print(mod.unique_slug('Привет мир', {'privet-mir', 'privet-mir-2'}))  # -> privet-mir-3
    print(mod.unique_slug('abcdefghij', {'abcdefghij'}, max_len=10))  # -> abcdefgh-2

if __name__ == '__main__':
    run_tests()
