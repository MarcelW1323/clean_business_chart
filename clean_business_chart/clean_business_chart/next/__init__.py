"""
The new generation of Clean Business Chart (experimental in 0.3): charts that follow the Clean Business Chart
visuals for Power BI, with the same comparisons, number rules and settings.

The column chart (``cbc.next.ColumnChart``) comes first. Names and settings can still change until version 1.0,
where these charts become ``cbc.ColumnChart`` and so on.
"""

from ._column import ColumnChart

__all__ = ["ColumnChart"]
