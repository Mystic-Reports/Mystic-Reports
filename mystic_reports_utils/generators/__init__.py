"""Report generator base classes.

This submodule provides AbstractReportGenerator, the base class for all
report generators that transform data into formatted output via renderers.
"""

from .generator import AbstractReportGenerator, FormatNonDefinedException

__all__ = [
    "AbstractReportGenerator",
    "FormatNonDefinedException",
]
