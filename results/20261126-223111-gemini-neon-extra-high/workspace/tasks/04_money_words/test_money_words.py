from decimal import Decimal
from money_words import amount_in_words


def expect_error(exc_type, val):
    try:
        res = amount_in_words(val)
    except exc_type:
        return
    raise AssertionError(f"Expected {exc_type.__name__} for {val!r}, got {res!r}")


def test_examples():
    assert amount_in_words(0) == "Ноль рублей 00 копеек"
    assert amount_in_words("1") == "Один рубль 00 копеек"
    assert amount_in_words("2.01") == "Два рубля 01 копейка"
    assert amount_in_words("11.11") == "Одиннадцать рублей 11 копеек"
    assert amount_in_words("21.22") == "Двадцать один рубль 22 копейки"
    assert (
        amount_in_words("1 234,50")
        == "Одна тысяча двести тридцать четыре рубля 50 копеек"
    )
    assert amount_in_words(2000) == "Две тысячи рублей 00 копеек"
    assert amount_in_words("1000001") == "Один миллион один рубль 00 копеек"
    assert amount_in_words("0.005") == "Ноль рублей 01 копейка"
    assert amount_in_words("999999999999.99") == (
        "Девятьсот девяносто девять миллиардов девятьсот "
        "девяносто девять миллионов девятьсот девяносто "
        "девять тысяч девятьсот девяносто девять рублей "
        "99 копеек"
    )


def test_grammar_and_boundaries():
    assert amount_in_words(Decimal("0.07")) == "Ноль рублей 07 копеек"
    assert amount_in_words("1234.5") == "Одна тысяча двести тридцать четыре рубля 50 копеек"
    assert amount_in_words("1\u00a0000\u00a0000,02") == "Один миллион рублей 02 копейки"
    assert amount_in_words(1000) == "Одна тысяча рублей 00 копеек"
    assert amount_in_words(21000) == "Двадцать одна тысяча рублей 00 копеек"
    assert amount_in_words(22000) == "Двадцать две тысячи рублей 00 копеек"
    assert amount_in_words(11000) == "Одиннадцать тысяч рублей 00 копеек"
    assert amount_in_words(112) == "Сто двенадцать рублей 00 копеек"
    assert amount_in_words(1000000000) == "Один миллиард рублей 00 копеек"
    assert amount_in_words(2000000000) == "Два миллиарда рублей 00 копеек"
    assert amount_in_words(5000000000) == "Пять миллиардов рублей 00 копеек"
    assert amount_in_words(1000000001) == "Один миллиард один рубль 00 копеек"
    assert amount_in_words(2002002002) == "Два миллиарда два миллиона две тысячи два рубля 00 копеек"
    assert amount_in_words("0.004") == "Ноль рублей 00 копеек"
    assert amount_in_words("0.995") == "Один рубль 00 копеек"
    assert amount_in_words("999999999999.994") == amount_in_words("999999999999.99")
    assert amount_in_words(Decimal("999999999999.9949999999999999999999999")) == amount_in_words("999999999999.99")
    assert amount_in_words(14) == "Четырнадцать рублей 00 копеек"
    assert amount_in_words(40) == "Сорок рублей 00 копеек"
    assert amount_in_words(90) == "Девяносто рублей 00 копеек"
    assert amount_in_words(300) == "Триста рублей 00 копеек"
    assert amount_in_words(400) == "Четыреста рублей 00 копеек"
    assert amount_in_words(500) == "Пятьсот рублей 00 копеек"
    assert amount_in_words(800) == "Восемьсот рублей 00 копеек"


def test_errors():
    expect_error(TypeError, 1.5)
    expect_error(TypeError, 0.0)
    expect_error(TypeError, True)
    expect_error(TypeError, False)
    expect_error(TypeError, None)
    expect_error(TypeError, [100])
    expect_error(ValueError, -1)
    expect_error(ValueError, "-0.01")
    expect_error(ValueError, Decimal("-0.001"))
    expect_error(ValueError, "999999999999.995")
    expect_error(ValueError, 1000000000000)
    expect_error(ValueError, Decimal("NaN"))
    expect_error(ValueError, Decimal("Infinity"))
    expect_error(ValueError, Decimal("-Infinity"))
    expect_error(ValueError, "")
    expect_error(ValueError, "   ")
    expect_error(ValueError, "abc")
    expect_error(ValueError, "12.34.56")
    expect_error(ValueError, "12,34.56")
    expect_error(ValueError, "NaN")
    expect_error(ValueError, "Infinity")
    expect_error(ValueError, "100 руб")


if __name__ == "__main__":
    test_examples()
    test_grammar_and_boundaries()
    test_errors()
    print("Task 04: ALL TESTS PASSED")
