"""The numbers as the visuals show them: multiplier, decimals, signs, minus sign and thousands"""

import pytest

from clean_business_chart.next._numbers import MINUS, THOUSANDS_SEPARATOR, NumberFormatter, choose_multiplier, decimals_for


@pytest.mark.parametrize(("biggest", "symbol"), [(999, ""), (1000, "k"), (15_000_000, "m"), (2.5e9, "b"), (-4e6, "m")])
def test_multiplier_keeps_the_details_below_1000(biggest, symbol):
    assert choose_multiplier(biggest).symbol == symbol


@pytest.mark.parametrize(("biggest", "maximum", "decimals"), [(29, 2, 1), (0.4, 2, 2), (154, 2, 0), (1234, 2, 0), (7.5, 0, 0)])
def test_decimals_fill_up_three_significant_digits(biggest, maximum, decimals):
    assert decimals_for(biggest, maximum) == decimals


def test_values_and_variances():
    f = NumberFormatter("en")
    assert f.value(-3, 0) == MINUS + "3"
    assert f.value(-0.04, 1) == "0.0"
    assert f.delta(0, 0) == "+0"
    assert f.delta(-0.04, 1) == MINUS + "0.0"
    assert f.delta(4, 0) == "+4"
    assert f.percent(16.88, 1) == "+16.9%"
    assert f.value(2.5, 0) == "3"


def test_thousands_from_four_digits_with_a_narrow_space():
    f = NumberFormatter("en")
    assert f.value(999, 0) == "999"
    assert f.value(1234, 0) == f"1{THOUSANDS_SEPARATOR}234"
    assert f.delta(-12345.6, 1) == f"{MINUS}12{THOUSANDS_SEPARATOR}345.6"


def test_dutch_decimal_comma():
    assert NumberFormatter("nl").value(1234.5, 1) == f"1{THOUSANDS_SEPARATOR}234,5"
