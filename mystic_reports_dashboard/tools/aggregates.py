"""Values a pivot cell or chart point carries while it is built.

A count or a sum is a number. The other aggregates carry parts that add up,
so a subtotal, a total or a folded group is the aggregate of its records,
not a sum or mean of its cells. Adding 0, an empty cell or ``sum()``'s
start, leaves a value as it is.
"""

# The aggregates a chart or a multi-source widget reads, as a selection
AGGREGATIONS = [
    ("count", "Count"),
    ("sum", "Sum"),
    ("avg", "Average"),
    ("max", "Maximum"),
    ("min", "Minimum"),
]

# What a pivot measure and a Big Number read, as a selection
MEASURE_AGGREGATIONS = [
    ("count", "Count"),
    ("share", "% Matching"),
    ("sum", "Sum"),
    ("avg", "Average"),
    ("min", "Minimum"),
    ("max", "Maximum"),
    ("count_distinct", "Distinct Count"),
]

# The digits after the decimal point a figure can be printed with
DECIMALS = [("0", "0"), ("1", "1"), ("2", "2"), ("3", "3")]


class Parts:
    __slots__ = ()

    def __radd__(self, other):
        return self + other

    def __round__(self, ndigits=None):
        return self


class Share(Parts):
    """Records matching a condition out of all the records."""

    __slots__ = ("matched", "total")

    def __init__(self, matched=0, total=0):
        self.matched = matched
        self.total = total

    def __add__(self, other):
        if isinstance(other, Share):
            return Share(self.matched + other.matched, self.total + other.total)
        return self if not other else NotImplemented

    def settle(self):
        return self.matched / self.total * 100 if self.total else 0.0


class Mean(Parts):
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
        return self.total / self.count if self.count else 0.0


class Extreme(Parts):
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
        return self.value if self.value is not None else 0.0


class Distinct(Parts):
    """A pivot's distinct count: the group a figure covers, a prefix of the
    row keys and a column (``None`` for every column), and the counts of
    every group, read at once (``tools.distinct_counts``).

    No count is the sum of the ones under it, so two figures added cover
    their smallest common group: the rows' common prefix, and their column
    if they share it. That is exact because every sum a pivot makes covers
    whole groups: a subtotal every leaf under its node, a row total every
    cell of its row, a column total every leaf of its column. Leaves
    sharing a longer prefix than their node hold all its records, so the
    same count.
    """

    __slots__ = ("counts", "rows", "column")

    def __init__(self, counts, rows, column):
        self.counts = counts
        self.rows = rows
        self.column = column

    def __add__(self, other):
        if isinstance(other, Distinct):
            common = 0
            for mine, theirs in zip(self.rows, other.rows, strict=False):
                if mine != theirs:
                    break
                common += 1
            column = self.column if self.column == other.column else None
            return Distinct(self.counts, self.rows[:common], column)
        return self if not other else NotImplemented

    def settle(self):
        return self.counts.get((self.rows, self.column), 0)


class Change(Parts):
    """A figure against the same figure of another period: the difference
    from it, or the percentage it changed by. Each side is what a cell of its
    period carries, so a total compares the two periods' totals."""

    __slots__ = ("percent", "current", "compared")

    def __init__(self, percent, current=0, compared=0):
        self.percent = percent
        self.current = current
        self.compared = compared

    def __add__(self, other):
        if isinstance(other, Change):
            return Change(
                self.percent,
                self.current + other.current,
                self.compared + other.compared,
            )
        return self if not other else NotImplemented

    def sides(self):
        """(compared, current), settled."""
        return settle(self.compared), settle(self.current)

    def settle(self):
        compared, current = self.sides()
        if not self.percent:
            return current - compared
        # Against nothing, a change has no percentage
        if not compared:
            return None
        return (current - compared) / abs(compared) * 100


def settle(value, ndigits=None):
    """The final value of what a cell or point carries; None for a change
    from nothing."""
    if not isinstance(value, Parts):
        return value
    value = value.settle()
    return round(value, ndigits) if ndigits is not None and value is not None else value
