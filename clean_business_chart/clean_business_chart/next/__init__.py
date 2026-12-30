"""
The new generation of Clean Business Chart (experimental in 0.3): charts inspired by the IBCS (International
Business Communication Standards) and by ISO 24896, drawn natively with matplotlib.

The column chart (``cbc.next.ColumnChart``) comes first. Names and settings can still change until version 1.0,
where these charts become ``cbc.ColumnChart`` and so on.
"""

from ._column import ColumnChart

__all__ = ["ColumnChart"]
