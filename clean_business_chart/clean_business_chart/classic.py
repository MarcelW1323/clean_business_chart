"""
The classic charts of Clean Business Chart (versions 0.1 and 0.2), under a second name.

``cbc.ColumnWithWaterfall`` and ``cbc.BarWithWaterfall`` keep working exactly as before. This module gives them a
second name, so a script can already say which generation it uses::

    import clean_business_chart as cbc
    cbc.classic.ColumnWithWaterfall(data=dataset)

The new generation is in ``cbc.next`` (experimental in 0.3). The classic charts only get bug fixes.
"""

from .barchartwithwaterfall import BarWithWaterfall
from .columnchartwithwaterfall import ColumnWithWaterfall

__all__ = ["BarWithWaterfall", "ColumnWithWaterfall"]
