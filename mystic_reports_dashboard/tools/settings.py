"""The settings a widget's figures are computed from: a chart's or a pivot's,
made of slots (what the records are grouped by) and measures (what is read
of them), and a simple table's, made of columns.

A widget builds them from its fields; the code computing the figures reads
the configuration through them alone, the hints its answer carries for
drawing included. The records' model and domain are not settings: the widget
gives them apart. Settings hold names, numbers and flags, never a record: a
field record read as superuser must not reach the code that reads the data
as the user. They are never changed once built: a step that needs them
otherwise makes others (``dataclasses.replace``), so the same settings serve
the figures and the drill-downs alike.
"""

from dataclasses import dataclass, field, replace
from functools import cached_property

from .aggregates import Change, Extreme, Mean, Share
from .listed_groups import group_key, group_value, is_folded


@dataclass(frozen=True, kw_only=True)
class ListedGroup:
    """One group a slot lists, in the slot's order."""

    # The values of the field it stands for, as a domain compares them
    values: tuple
    # The group as ``read_group`` gives it; a folded group is
    # ``{"group_of": values, "label": name}``
    raw: object
    # What it is keyed by: the value, or the folded group's own key
    key: object

    @classmethod
    def of(cls, raw_value):
        """The group of one value, as ``read_group`` returns it."""
        return cls(
            values=(group_value(raw_value),), raw=raw_value, key=group_key(raw_value)
        )


@dataclass(frozen=True, kw_only=True)
class Slot:
    """What a chart's axis or series, or a pivot's row or column, groups the
    records by, and which of the groups it shows."""

    field_name: str
    # A date's interval: day, week, month, quarter, year
    granularity: str | None = None
    # A pivot's header over the slot's groups
    label: str = ""
    # The model a Many2one refers to, and a field of that model the groups
    # are labelled by in place of the records' names
    relation: str | None = None
    display_field: str | None = None
    # Which groups are shown (``GROUPS_POLICIES``), the listed ones in the
    # group set's order, and the name of the Others group
    groups_policy: str = "found"
    listed: tuple[ListedGroup, ...] = ()
    others_label: str = ""
    # The names and the chart colours the group set gives its groups, by key
    labels: dict = field(default_factory=dict)
    colors: dict = field(default_factory=dict)

    @property
    def groupby(self):
        """The slot as ``read_group`` groups by it and keys its groups."""
        if self.granularity:
            return f"{self.field_name}:{self.granularity}"
        return self.field_name

    @property
    def listed_values(self):
        """Every value of the field the listed groups stand for."""
        return [value for group in self.listed for value in group.values]

    def fold(self, raw_value):
        """(key, raw value) of one grouped value: a value a set line folds
        into a group is keyed and carried as that group."""
        key = group_key(raw_value)
        group = self.folding.get(key)
        if group:
            return group.key, group.raw
        return key, raw_value

    def date_ranges(self, groups):
        """The intervals of the slot's date groups by label, as ``read_group``
        bounds them: ``from`` and ``to``, in UTC for a datetime. Empty for a
        slot on another field."""
        groupby = self.groupby
        return {
            group[groupby]: group["__range"][groupby]
            for group in groups
            if group.get("__range", {}).get(groupby)
        }

    @cached_property
    def folding(self):
        """The folded group each value a group set line folds stands for, by
        that value."""
        return {
            value: group
            for group in self.listed
            if is_folded(group.raw)
            for value in group.values
        }


@dataclass(frozen=True, kw_only=True)
class Measure:
    """What one measure reads of a group's records, and how its figures are
    shown."""

    # count, share (of the records its condition matches), sum, avg, min,
    # max, count_distinct (of the records a many2one refers to)
    aggregation: str = "count"
    # The field aggregated; a count and a share count the records
    field_name: str = "__count"
    # A domain: only the records it matches are aggregated; for a share, the
    # records counted as matching
    condition: list = field(default_factory=list)
    # Replaces the header made of the aggregation and the field
    title: str = ""
    # "0" to "3"; without, a whole number prints as one, another with two
    decimals: str | None = None
    format_as_time: bool = False
    # absolute, or a share of a base: pct_col, pct_row, pct_total, pct_parent
    show_values_as: str = "absolute"
    # Print nothing instead of 0
    blank_zero: bool = False
    # Which of the measure's figures a figure is shaded against: none, row,
    # column, table
    color_scale: str = "none"
    # The scale's colours, as ``mystic.dashboard.palette._chart_data`` gives
    # them; None without a scale
    palette: dict | None = None
    # none; previous: the figure of the period compared with; difference,
    # change: the figure against that period's, minus it or as the
    # percentage it changed by
    comparison: str = "none"
    # The period compared with, half-open, in the user's timezone
    compared_with: tuple | None = None
    # The name of the Mystic period compared with; empty for the period just
    # before, as long
    compared_name: str = ""

    @property
    def filtered(self):
        """Whether the measure is read from the records its condition
        matches; a share always is, its condition naming the matching
        records."""
        return bool(self.condition) or self.aggregation == "share"

    def reads(self, period):
        """Whether the measure's figures are read from the records of
        ``period``: the period compared with, or None for the one the table
        shows."""
        if period is None:
            return self.comparison != "previous"
        return self.comparison != "none" and self.compared_with == period

    @property
    def empty(self):
        """What a cell without records carries: no figure in either period
        is no change either."""
        if self.comparison in ("difference", "change"):
            return Change(self.comparison == "change")
        return 0

    @property
    def distinct(self):
        """Whether the measure counts distinct values: read by
        ``tools.distinct_counts`` for every level at once rather than from
        the ``read_group`` groups, as no level adds up."""
        return self.aggregation == "count_distinct"

    def specs(self, index):
        """The ``read_group`` fields the measure reads, aliased by its index
        so two measures over one field stay apart. A count or a share reads
        the group's record count; an average, the sum and count behind it; a
        distinct count, nothing."""
        if self.aggregation in ("count", "share") or self.distinct:
            return []
        if self.aggregation == "avg":
            return [
                f"__m{index}_sum:sum({self.field_name})",
                f"__m{index}_count:count({self.field_name})",
            ]
        return [f"__m{index}:{self.aggregation}({self.field_name})"]

    def value(self, index, group):
        """The measure's value in one group, as a cell carries it."""
        if self.aggregation == "count":
            return group["__count"]
        if self.aggregation == "share":
            return Share(group["__count"], 0)
        if self.aggregation == "avg":
            return Mean(group[f"__m{index}_sum"] or 0, group[f"__m{index}_count"] or 0)
        value = group[f"__m{index}"]
        if self.aggregation in ("min", "max"):
            # Only records with a value count; 0 is one
            if value is False:
                value = None
            return Extreme(min if self.aggregation == "min" else max, value)
        return value or 0

    @property
    def formatting(self):
        """What the browser formats the measure's figures by."""
        return {
            "aggregation": self.aggregation,
            "show_values_as": self.show_values_as,
            "format_as_time": self.format_as_time,
            "decimals": self.decimals,
            "color_scale": self.color_scale,
            "palette": self.palette,
            "comparison": self.comparison,
        }


@dataclass(frozen=True, kw_only=True)
class ChartSettings:
    """A chart's: its axis and series, its measure, and how it is drawn."""

    axis: Slot
    series: Slot | None = None
    measure: Measure
    # bar, line, pie; a pie has no slice to give a date without records
    chart_type: str = "bar"
    # The categories kept, largest first; 0 keeps them all
    top_n: int = 0
    # The rest of them as one Others category
    top_n_others: bool = False
    stacked: bool = False
    # Stacked, each series as its share of the category
    stacked_100: bool = False
    show_value_labels: bool = False
    # The dates no record falls on, drawn over the period when there is one:
    # its bounds in the user's timezone, half-open
    show_empty_dates: bool = False
    period_bounds: tuple | None = None

    @property
    def slots(self):
        """The axis, then the series when there is one."""
        return [self.axis, self.series] if self.series else [self.axis]


@dataclass(frozen=True, kw_only=True)
class PivotSettings:
    """A pivot table's: its rows, its column, its measures, and how it is
    drawn."""

    # Without rows, one row of every record
    rows: tuple[Slot, ...]
    # Without a column, a pivot of the rows alone
    column: Slot | None = None
    measures: tuple[Measure, ...]
    show_row_totals: bool = True
    show_col_totals: bool = True
    # Whether a lone measure is named under each column value: auto (a share
    # or a titled measure), always, never; several measures always are
    measure_headers: str = "auto"
    # columns, rows
    measures_in: str = "columns"
    # horizontal, vertical
    header_orientation: str = "horizontal"
    # wrap, full, truncate
    row_label_width: str = "wrap"
    # As a chart's
    show_empty_dates: bool = False
    period_bounds: tuple | None = None

    @property
    def slots(self):
        """The rows, then the column when there is one."""
        return [*self.rows, self.column] if self.column else list(self.rows)

    @property
    def groupby(self):
        """The grouping of every query of the pivot."""
        return [slot.groupby for slot in self.slots]

    @property
    def compared_periods(self):
        """The periods the measures compare with, each once."""
        return list(
            dict.fromkeys(
                measure.compared_with
                for measure in self.measures
                if measure.comparison != "none"
            )
        )

    def for_period(self, period):
        """The settings of the queries over ``period``: one a measure
        compares with, or None for the one the table shows. A measure not
        read from it stands as a count, which reads nothing the queries do
        not already: its figures there are not taken."""
        return replace(
            self,
            measures=tuple(
                measure if measure.reads(period) else Measure()
                for measure in self.measures
            ),
        )

    @property
    def measure_specs(self):
        """The fields of the main query: the record count, and what the
        measures without a condition read. A measure with one, and a share's
        matching records, have a query of their own."""
        specs = ["__count"]
        for index, measure in enumerate(self.measures):
            if not measure.filtered:
                specs += measure.specs(index)
        return specs


@dataclass(frozen=True, kw_only=True)
class Column:
    """One column of a simple table: a field of its records."""

    field_name: str
    # As ``ir.model.fields`` names it: a boolean reads Yes or No, a selection
    # its label, and a value object of another type its text
    field_type: str
    label: str


@dataclass(frozen=True, kw_only=True)
class SimpleTableSettings:
    """A simple table's: its columns, which records are its rows and in what
    order, and how it is drawn."""

    columns: tuple[Column, ...]
    # As ``search`` takes it
    order: str = "id DESC"
    # The rows kept, in that order; 0 keeps them all
    limit: int = 0
    # horizontal, vertical
    header_orientation: str = "horizontal"
