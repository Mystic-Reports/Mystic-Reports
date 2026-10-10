"""Values a pivot cell carries while the table is built.

A count or a sum is a number and adds up as one. The other aggregates are
carried by parts that add up as well, so a subtotal, a total or a folded
group is the aggregate of its records rather than a sum or a mean of its
cells. ``settle()`` takes the value once the table is complete. ``sum()``
starts from 0 and a cell without records reads 0, so adding a zero leaves a
value as it is.
"""


class _Parts:
    __slots__ = ()

    def __radd__(self, other):
        return self + other

    def __round__(self, ndigits=None):
        return self


class Share(_Parts):
    """Records matching a condition out of all the records of a cell."""

    __slots__ = ("matched", "total")

    def __init__(self, matched=0, total=0):
        self.matched = matched
        self.total = total

    def __add__(self, other):
        if isinstance(other, Share):
            return Share(self.matched + other.matched, self.total + other.total)
        return self if not other else NotImplemented

    def settle(self):
        return round(self.matched / self.total * 100, 2) if self.total else 0.0


class Mean(_Parts):
    """The sum and the count of values behind an average."""

    __slots__ = ("total", "count")

    def __init__(self, total=0, count=0):
        self.total = total
        self.count = count

    def __add__(self, other):
        if isinstance(other, Mean):
            return Mean(self.total + other.total, self.count + other.count)
        return self if not other else NotImplemented

    def settle(self):
        return round(self.total / self.count, 2) if self.count else 0.0


class Extreme(_Parts):
    """A minimum or a maximum; ``None`` while no record has a value."""

    __slots__ = ("pick", "value")

    def __init__(self, pick, value=None):
        self.pick = pick
        self.value = value

    def __add__(self, other):
        if isinstance(other, Extreme):
            if self.value is None:
                return other
            if other.value is None:
                return self
            return Extreme(self.pick, self.pick(self.value, other.value))
        return self if not other else NotImplemented

    def settle(self):
        return round(self.value, 2) if self.value is not None else 0.0


def settle(value):
    """The value of a cell or a total once the table is complete."""
    return value.settle() if isinstance(value, _Parts) else value
