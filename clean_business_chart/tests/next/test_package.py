"""The package keeps its classic names and offers the new generation beside them"""

import clean_business_chart as cbc


def test_classic_names_stay():
    assert cbc.ColumnWithWaterfall is cbc.classic.ColumnWithWaterfall
    assert cbc.BarWithWaterfall is cbc.classic.BarWithWaterfall


def test_next_exists():
    assert cbc.next.__all__ == []
