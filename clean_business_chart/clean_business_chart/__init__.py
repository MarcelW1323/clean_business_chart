"""Top-level package for Clean Business Chart."""

__author__ = """Marcel Wuijtenburg"""
__email__ = 'marcelw1323@gmail.com'
__version__ = '0.3.0.dev0'

from .clean_business_chart import *              # Class GeneralChart with general variables for unity
from .general_functions import *                 # Diverse set of functions to be used with all kind of charts
from .multiplier import *                        # Class Multiplier
from .deltachart import *                        # Class DeltaChart
from .columnchartwithwaterfall import *          # Class ColumnWithWaterfall
from .barchartwithwaterfall import *             # Class BarWithWaterfall
from .exceptions import *                        # Diverse set of custom TypeError-classes

from . import classic                            # The charts above under a second name (cbc.classic.ColumnWithWaterfall)
from . import next                               # The new generation (cbc.next.ColumnChart), still experimental


