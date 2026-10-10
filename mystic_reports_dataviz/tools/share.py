"""The value of a *% Matching* measure while a pivot is built."""


class Share:
    """Records matching a condition out of all the records of a cell.

    Shares add up by their parts, so a subtotal, a total or a folded group is
    the share of the sum, never a sum or a mean of percentages. ``sum()``
    starts from 0 and an empty cell reads 0, so adding a zero is a no-op.
    """

    __slots__ = ("matched", "total")

    def __init__(self, matched=0, total=0):
        self.matched = matched
        self.total = total

    def __add__(self, other):
        if isinstance(other, Share):
            return Share(self.matched + other.matched, self.total + other.total)
        if not other:
            return self
        return NotImplemented

    __radd__ = __add__

    def __round__(self, ndigits=None):
        return self

    def percent(self):
        """The share in percent; an empty base has none to report."""
        return round(self.matched / self.total * 100, 2) if self.total else 0.0
