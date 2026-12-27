from collections import defaultdict

from odoo import Command, api, exceptions, fields, models
from odoo.osv import expression

from odoo.addons.mystic_reports_utils.models.mystic_period import previous_bounds

from ..tools.aggregates import Change, Distinct, Share, settle
from ..tools.date_groups import DATE_INTERVALS, time_order
from ..tools.distinct_counts import distinct_counts
from ..tools.drilldown import drill_value, group_domain
from ..tools.listed_groups import (
    GROUP_SET_HELP,
    GROUPS_POLICIES,
    GROUPS_POLICY_HELP,
    OTHERS_LABEL_HELP,
    arrange_flat_keys,
    arrange_keys,
    check_groups_configuration,
    group_key,
    listed_groups_domain,
    others_groups,
    slot_rank,
)
from ..tools.settings import Measure, PivotSettings


class MysticDashboardWidgetTablePivot(models.Model):
    """A pivot table's configuration and figures: its rows, column and
    measures; its groups, headers, cells, totals and shares, its rows as a
    hierarchy with subtotals."""

    # A file per type of widget (`mystic.dashboard.widget`)
    # pylint: disable-next=consider-merging-classes-inherited
    _inherit = "mystic.dashboard.widget"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    pivot_col_field_id = fields.Many2one(
        "ir.model.fields",
        string="Column Field",
        domain="[('id', 'in', groupable_field_ids)]",
        help="Field to group by as columns in pivot table",
        ondelete="cascade",
    )

    pivot_col_relation_model_id = fields.Many2one(
        "ir.model",
        string="Column Field Related Model",
        compute="_compute_pivot_col_relation_model",
        store=True,
        help="The model referenced by the column field (for relational fields)",
    )

    pivot_col_display_field_id = fields.Many2one(
        "ir.model.fields",
        string="Column Display Field",
        domain="[('model_id', '=', pivot_col_relation_model_id), "
        "('ttype', 'in', ['char', 'text', 'selection']), ('store', '=', True)]",
        help="Field from the related model to use as display name",
        ondelete="set null",
    )

    # Date/datetime field detection and granularity for column field
    pivot_col_is_date_field = fields.Boolean(
        string="Column Field Is Date",
        compute="_compute_pivot_col_is_date_field",
        store=True,
        help="True if the column field is date or datetime type",
    )

    pivot_col_date_granularity = fields.Selection(
        DATE_INTERVALS,
        string="Column Date Granularity",
        help="Grouping interval for date/datetime column field. "
        "Leave empty for default.",
    )

    pivot_col_field_type = fields.Selection(
        related="pivot_col_field_id.ttype",
        string="Column Field Type",
        readonly=True,
    )

    pivot_col_groups_policy = fields.Selection(
        GROUPS_POLICIES,
        string="Column Groups Shown",
        default="found",
        required=True,
        help=GROUPS_POLICY_HELP,
    )

    pivot_col_others_label = fields.Char(
        string="Column Others Label",
        help=OTHERS_LABEL_HELP,
    )

    pivot_col_group_set_id = fields.Many2one(
        "dataviz.group.set",
        string="Column Group Set",
        ondelete="restrict",
        help=GROUP_SET_HELP,
    )

    pivot_dimension_ids = fields.One2many(
        "mystic.dashboard.widget.pivot.dimension",
        "widget_id",
        string="Pivot Dimensions",
        copy=True,
        help="Row dimensions for hierarchical grouping in pivot tables. "
        "Leave empty for a line per measure, over every record.",
    )

    pivot_measure_ids = fields.One2many(
        "mystic.dashboard.widget.pivot.measure",
        "widget_id",
        string="Pivot Measures",
        copy=True,
        help="Calculated measures for pivot table cells",
    )

    pivot_fills_dates = fields.Boolean(
        compute="_compute_pivot_fills_dates",
        help="Whether the pivot has a date it can show the empty intervals "
        "of: its column, or its only row dimension",
    )

    pivot_show_row_totals = fields.Boolean(
        string="Show Row Totals",
        default=True,
        help="Display total column summing values across each row",
    )

    pivot_show_col_totals = fields.Boolean(
        string="Show Column Totals",
        default=True,
        help="Display total row summing values down each column",
    )

    pivot_measure_headers = fields.Selection(
        [
            ("auto", "When needed"),
            ("always", "Always"),
            ("never", "Never for a single measure"),
        ],
        string="Measure Headers",
        default="auto",
        required=True,
        help="Whether a column header names the measure under the column "
        "value. When needed: only for a share or a titled measure. Never: a "
        "single measure gets no header row of its own, whatever it is. "
        "Several measures are always named.",
    )

    pivot_measures_in = fields.Selection(
        [
            ("columns", "Columns"),
            ("rows", "Rows"),
        ],
        string="Measures In",
        default="columns",
        required=True,
        help="Show several measures side by side under each column value, or "
        "one under the other in each row: a narrower and longer table. A "
        "single measure looks the same either way.",
    )

    table_row_label_width = fields.Selection(
        [
            ("wrap", "Wrap"),
            ("full", "Full Width"),
            ("truncate", "Truncate"),
        ],
        default="wrap",
        help="How much room row labels get: wrap them within a capped width, "
        "let the column grow to the longest label, or keep one line and cut "
        "what does not fit (the full text stays in the tooltip).",
    )

    # -------------------------------------------------------------------------
    # COMPUTES, ONCHANGES AND CHECKS
    # -------------------------------------------------------------------------

    @api.depends("pivot_col_field_id", "pivot_col_field_id.relation")
    def _compute_pivot_col_relation_model(self):
        for record in self:
            record.pivot_col_relation_model_id = record._relation_model(
                record.sudo().pivot_col_field_id
            )

    @api.depends("pivot_col_field_id", "pivot_col_field_id.ttype")
    def _compute_pivot_col_is_date_field(self):
        """Detect if the column field is a date/datetime field"""
        for record in self:
            field_type = (
                record.sudo().pivot_col_field_id.ttype
                if record.pivot_col_field_id
                else False
            )
            record.pivot_col_is_date_field = field_type in ("date", "datetime")

    @api.depends("pivot_col_is_date_field", "pivot_dimension_ids.is_date_field")
    def _compute_pivot_fills_dates(self):
        for record in self:
            dimensions = record.pivot_dimension_ids
            record.pivot_fills_dates = record.pivot_col_is_date_field or (
                len(dimensions) == 1 and dimensions.is_date_field
            )

    @api.onchange("model_id")
    def _table_pivot_reset_model_fields(self):
        """A new model: the rows, the measures and the column name the old
        one's fields; without measures a pivot counts."""
        self.pivot_dimension_ids = [Command.clear()]
        self.pivot_measure_ids = [Command.clear()]
        self.pivot_col_field_id = False
        self.pivot_col_display_field_id = False
        self.pivot_col_date_granularity = False
        self._table_pivot_reset_col_groups()

    @api.onchange("pivot_col_field_id")
    def _onchange_pivot_col_field_id(self):
        """Clear display field and date granularity when column field changes"""
        self.pivot_col_display_field_id = False
        if not self.pivot_col_is_date_field:
            self.pivot_col_date_granularity = False
        self._table_pivot_reset_col_groups()

    def _table_pivot_reset_col_groups(self):
        """Another column field means other values: the group set belongs to
        the previous one."""
        self.pivot_col_groups_policy = "found"
        self.pivot_col_group_set_id = False

    @api.constrains(
        "pivot_col_field_id", "pivot_col_groups_policy", "pivot_col_group_set_id"
    )
    def _check_pivot_col_groups(self):
        for record in self:
            check_groups_configuration(
                self.env,
                record.sudo().pivot_col_field_id,
                record.pivot_col_groups_policy,
                record.pivot_col_group_set_id,
            )

    @api.constrains(
        "model_id",
        "widget_type",
        "table_mode",
        "date_field_id",
        "pivot_col_field_id",
        "pivot_dimension_ids",
        "pivot_measure_ids",
    )
    def _check_table_pivot_config(self):
        """Refuse a pivot table with a row it cannot group by, a measure it
        cannot aggregate or a share that says nothing, or comparing periods
        it cannot line up."""
        for record in self.filtered(lambda widget: widget._table_is("pivot")):
            record_sudo = record.sudo()
            record._table_pivot_check_shares()
            record._table_pivot_check_comparison()
            for dimension in record_sudo.pivot_dimension_ids:
                record._validate_groupable(dimension.field_id, self.env._("Pivot Row"))
            for measure in record_sudo.pivot_measure_ids:
                if measure.aggregation != "count_distinct":
                    record._validate_aggregatable(measure.field_id)
                    continue
                # Counted in SQL as a groupby is read: stored, or related
                # with compute_sudo
                record._validate_groupable(
                    measure.field_id, self.env._("Distinct Count")
                )
                # Without a field, the measure's own check refuses it
                if measure.field_id and measure.field_id.ttype != "many2one":
                    raise exceptions.ValidationError(
                        self.env._(
                            "A distinct count counts the records a Many2one "
                            "field refers to; %(field)s is a %(type)s field.",
                            field=measure.field_id.field_description,
                            type=measure.field_id.ttype,
                        )
                    )

    def _table_pivot_check_shares(self):
        """Refuse a share of the column or of the parent group on a table
        without row dimensions, and any share on one without a column either:
        the figure is all of what it is a share of, so it is always 100% and
        reads as a finding."""
        self_sudo = self.sudo()
        if self_sudo.pivot_dimension_ids:
            return
        shares = set(self_sudo.pivot_measure_ids.mapped("show_values_as"))
        if not self_sudo.pivot_col_field_id and shares - {"absolute"}:
            raise exceptions.ValidationError(
                self.env._(
                    "Without row dimensions and a column field, a share is "
                    "always 100%. Show the measure's own value, or add a row "
                    "dimension or a column field."
                )
            )
        if shares & {"pct_col", "pct_parent"}:
            raise exceptions.ValidationError(
                self.env._(
                    "Without row dimensions, a share of the column or of the "
                    "parent group is always 100%. Show the measure as a share "
                    "of the row, or add a row dimension."
                )
            )

    def _table_pivot_check_comparison(self):
        """Refuse a measure compared with another period on a table without
        a date field to read the periods on, or grouped by that date: the
        other period's days would be rows or columns of their own."""
        self_sudo = self.sudo()
        if all(m.comparison == "none" for m in self_sudo.pivot_measure_ids):
            return
        date_field = self_sudo.date_field_id
        if not date_field:
            raise exceptions.ValidationError(
                self.env._(
                    "A measure compared with another period needs the widget's "
                    "date field: the periods are read on it."
                )
            )
        grouped = self_sudo.pivot_dimension_ids.field_id | self_sudo.pivot_col_field_id
        if date_field in grouped:
            raise exceptions.ValidationError(
                self.env._(
                    "A table comparing periods cannot group by %(field)s, the "
                    "date the periods are read on: the days of each period "
                    "would not line up.",
                    field=date_field.field_description,
                )
            )

    @api.constrains("model_id", "pivot_col_field_id")
    def _check_table_pivot_selectable_fields(self):
        """Refuse a column field the pivot cannot group by."""
        for record in self:
            record._validate_groupable(
                record.sudo().pivot_col_field_id, self.env._("Pivot Column")
            )

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

    def _table_pivot_settings(self):
        """The pivot table's settings, from its fields."""
        self.ensure_one()
        self_sudo = self.sudo()
        col_field = self_sudo.pivot_col_field_id
        return PivotSettings(
            rows=tuple(
                self._slot(
                    dim.field_id,
                    dim.groups_policy,
                    dim.group_set_id,
                    dim.others_label,
                    granularity=dim.date_granularity,
                    title=dim.title,
                    display_field=dim.display_field_id,
                )
                for dim in self_sudo.pivot_dimension_ids.sorted("sequence")
            ),
            column=(
                self._slot(
                    col_field,
                    self.pivot_col_groups_policy,
                    self_sudo.pivot_col_group_set_id,
                    self.pivot_col_others_label,
                    granularity=self.pivot_col_date_granularity,
                    display_field=self_sudo.pivot_col_display_field_id,
                )
                if col_field
                else None
            ),
            # Without a measure, the records are counted
            measures=tuple(
                self._table_pivot_measure(measure)
                for measure in self_sudo.pivot_measure_ids.sorted("sequence")
            )
            or (Measure(),),
            show_row_totals=self.pivot_show_row_totals,
            show_col_totals=self.pivot_show_col_totals,
            measure_headers=self.pivot_measure_headers,
            measures_in=self.pivot_measures_in,
            header_orientation=self.table_header_orientation,
            row_label_width=self.table_row_label_width,
            show_empty_dates=self.show_empty_dates,
            period_bounds=self._empty_dates_period(),
        )

    def _table_pivot_measure(self, measure):
        """The settings of a pivot measure.

        :param measure: the measure's record, its field read as superuser
        """
        # A count's records are counted, never a duration, whatever its
        # field and time format were set to before it became a count
        counted = measure.aggregation in ("count", "share")
        palette = None
        if measure.color_scale != "none":
            # A scale is a gradient: without a palette of its own,
            # Red-Yellow-Green rather than the dashboard's palette, which keeps
            # categories apart
            palette = (
                measure.palette_id
                or measure.env.ref("mystic_reports_dashboard.palette_red_yellow_green")
            )._chart_data()
        compared_with = None
        if measure.comparison != "none":
            bounds = self._period_bounds()
            if not bounds:
                raise exceptions.UserError(
                    self.env._(
                        "A measure compares with another period, and the "
                        "table has no period to count it from."
                    )
                )
            period = measure.comparison_period_id
            # A month is compared with the month before, not with as many
            # days before it
            compared_with = (
                period.get_bounds(bounds)
                if period
                else previous_bounds(bounds, calendar_months=True)
            )
        return Measure(
            aggregation=measure.aggregation,
            field_name="__count" if counted else measure.field_id.name,
            condition=measure._condition_domain(),
            title=measure.title or "",
            decimals=measure.decimals or None,
            format_as_time=measure.format_as_time
            and not counted
            and measure.aggregation != "count_distinct",
            show_values_as=measure.show_values_as,
            blank_zero=measure.blank_zero,
            color_scale=measure.color_scale,
            palette=palette,
            comparison=measure.comparison,
            compared_with=compared_with,
            compared_name=measure.comparison_period_id.name or "",
        )

    def _table_pivot_settle_cells(
        self, matrix_rows, row_totals, col_totals, grand_total
    ):
        """Take the values cells and totals carry as parts; a row keeps the
        two counts behind each share in ``cells_ratio``, and the two figures
        behind each change in ``cells_compared``, for their tooltips.

        :return: (row_totals, col_totals, grand_total), settled
        """

        def settled(values):
            return [settle(value, 2) for value in values]

        for row in matrix_rows:
            ratios = [
                [v.matched, v.total] if isinstance(v, Share) else None
                for v in row["cells"]
            ]
            if any(ratios):
                row["cells_ratio"] = ratios
            compared = [
                list(v.sides()) if isinstance(v, Change) else None for v in row["cells"]
            ]
            if any(compared):
                row["cells_compared"] = compared
            row["cells"] = settled(row["cells"])
            if "cells_absolute" in row:
                row["cells_absolute"] = settled(row["cells_absolute"])
        return (
            [settled(totals) for totals in row_totals],
            settled(col_totals),
            settled(grand_total),
        )

    def _table_pivot_blank_zero_cells(self, matrix_rows, measures):
        """Empty the zero cells of the *Blank when zero* measures.

        Runs after the totals are summed: they stay numbers, a total of
        nothing is still a total. The absolute values behind shares are
        emptied alike, so a blank cell has no tooltip of 0.
        """
        blank = [measure.blank_zero for measure in measures]
        if not any(blank):
            return
        num_measures = len(measures)
        for row in matrix_rows:
            for name in ("cells", "cells_absolute"):
                cells = row.get(name)
                if not cells:
                    continue
                for index, value in enumerate(cells):
                    if blank[index % num_measures] and not value:
                        cells[index] = None

    def _table_pivot_group_cell(self, group, settings):
        """Where one ``read_group`` group lands: (row key, row raw values,
        column key, column raw value), folded groups already folded."""
        col_slot = settings.column
        row_values = []
        row_raw_values = []
        for row_slot in settings.rows:
            # A date's groupby includes its interval (e.g., "date:month")
            raw_val = group.get(row_slot.groupby, False)
            key, raw_val = row_slot.fold(raw_val)
            row_raw_values.append(raw_val)
            row_values.append(key)
        col_key = col_raw = None
        if col_slot:
            col_raw = group.get(col_slot.groupby, False)
            col_key, col_raw = col_slot.fold(col_raw)
        return tuple(row_values), row_raw_values, col_key, col_raw

    def _table_pivot_parse_groups(self, groups, settings, filtered_groups=()):
        """
        Parse read_group results into pivot data structures.

        ``filtered_groups`` holds ``(measure indexes, groups)`` per condition,
        the groups those measures are read from.

        Returns:
            tuple: (row_key_tuples, col_keys, data_map, row_raw_data, col_raw_data)
        """
        row_key_tuples = []  # Preserve Odoo's order from read_group
        col_keys = []
        data_map = {}
        row_raw_data = {}
        col_raw_data = {}
        seen_row_keys = set()
        seen_col_keys = set()
        measures = settings.measures

        for group in groups:
            row_key_tuple, row_raw_values, col_key, col_raw = (
                self._table_pivot_group_cell(group, settings)
            )

            # Add to list only if not seen (preserves Odoo's order)
            if row_key_tuple not in seen_row_keys:
                row_key_tuples.append(row_key_tuple)
                seen_row_keys.add(row_key_tuple)
                row_raw_data[row_key_tuple] = row_raw_values

            # Add to list only if not seen (preserves Odoo's order)
            if settings.column and col_key not in seen_col_keys:
                col_keys.append(col_key)
                seen_col_keys.add(col_key)
                col_raw_data[col_key] = col_raw

            # Groups folded into one cell add up; a share's base is all the
            # cell's records
            for measure_idx, measure in enumerate(measures):
                if measure.aggregation == "share":
                    value = Share(0, group["__count"])
                elif measure.filtered or measure.distinct:
                    continue
                else:
                    value = measure.value(measure_idx, group)
                cell = (row_key_tuple, col_key, measure_idx)
                data_map[cell] = data_map.get(cell, 0) + value

        for measure_indexes, found in filtered_groups:
            for group in found:
                row_key_tuple, _, col_key, _ = self._table_pivot_group_cell(
                    group, settings
                )
                for measure_idx in measure_indexes:
                    cell = (row_key_tuple, col_key, measure_idx)
                    value = measures[measure_idx].value(measure_idx, group)
                    data_map[cell] = data_map.get(cell, 0) + value

        for cell, value in data_map.items():
            data_map[cell] = round(value, 2)

        # Return data in the order Odoo provided via orderby parameter
        return (
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        )

    def _table_pivot_distinct_cells(self, model, base_domain, settings):
        """The cells of the distinct counts: each a ``Distinct`` over the
        counts of every group the table shows, read in one query for the
        measures without a condition and one per condition.

        :param base_domain: the widget's domain, before the slots keep their
            listed values
        :return: ``{(row key, column key, measure index): Distinct}``
        """
        measures, slots = settings.measures, settings.slots
        by_condition = {}
        for index, measure in enumerate(measures):
            if measure.distinct:
                by_condition.setdefault(repr(measure.condition), []).append(index)
        if not by_condition:
            return {}
        depth = len(settings.rows)
        # Every prefix of the rows, with the column and without it: a cell,
        # a subtotal, their totals along the row, and the column's totals
        prefixes = [tuple(range(size)) for size in range(depth + 1)]
        grouping_sets = prefixes
        if settings.column:
            grouping_sets = prefixes + [prefix + (depth,) for prefix in prefixes]
        # The records of Others are a group of the query, not left out
        domain = expression.AND(
            [
                base_domain,
                listed_groups_domain(
                    [slot for slot in slots if slot.groups_policy == "listed"]
                ),
            ]
        )
        cells = {}
        for indexes in by_condition.values():
            found = distinct_counts(
                model,
                expression.AND([domain, measures[indexes[0]].condition]),
                slots,
                grouping_sets,
                [measures[index].field_name for index in indexes],
            )
            for position, index in enumerate(indexes):
                counts = {}
                for (grouping_set, keys), values in found.items():
                    if settings.column and depth in grouping_set:
                        group = (keys[:-1], keys[-1])
                    else:
                        group = (keys, None)
                    counts[group] = values[position]
                for rows, column in counts:
                    if len(rows) == depth and (
                        column is not None or not settings.column
                    ):
                        cells[(rows, column, index)] = Distinct(counts, rows, column)
        return cells

    def _table_pivot_measure_header_label(self, measure):
        """Column header for one measure: what is aggregated, and how it is shown.

        Measures can repeat the same aggregate over the same field, so a share
        names the base it is taken from. A configured title replaces the whole
        header, share included — otherwise a short one would be impossible.
        """
        if measure.title:
            return measure.title

        if measure.aggregation == "share":
            label = self.env._("% Matching")
        elif measure.aggregation == "count":
            label = self.env._("Count")
        else:
            field_name = measure.field_name
            try:
                field_description = self.env[self.model_name].fields_get([field_name])
                field_label = field_description.get(field_name, {}).get(
                    "string", field_name
                )
            except Exception:
                field_label = field_name

            agg_labels = {
                "sum": self.env._("Sum"),
                "avg": self.env._("Average"),
                "min": self.env._("Min"),
                "max": self.env._("Max"),
                "count_distinct": self.env._("Distinct count"),
            }
            agg = measure.aggregation
            agg_label = agg_labels.get(agg, agg.capitalize())
            label = f"{agg_label}: {field_label}"

        if measure.condition and measure.aggregation != "share":
            label = f"{label} ({self.env._('filtered')})"

        share_labels = {
            "pct_col": self.env._("% of column"),
            "pct_row": self.env._("% of row"),
            "pct_total": self.env._("% of total"),
            "pct_parent": self.env._("% of parent group"),
        }
        share_label = share_labels.get(measure.show_values_as)
        if share_label:
            label = f"{label} ({share_label})"

        period = measure.compared_name or self.env._("previous period")
        if measure.comparison == "previous":
            return f"{label} ({period})"
        if measure.comparison == "difference":
            return self.env._(
                "%(label)s (difference from %(period)s)", label=label, period=period
            )
        if measure.comparison == "change":
            return self.env._(
                "%(label)s (%% change from %(period)s)", label=label, period=period
            )
        return label

    def _table_pivot_build_headers(self, settings, col_keys, col_raw_data, col_display):
        """
        Build row and column headers for pivot table.

        Header generation logic is independent from matrix building and easier
        to test in isolation.

        Returns:
            tuple: (row_headers, col_headers, measure_labels)
        """
        col_slot, measures = settings.column, settings.measures
        row_headers = [slot.label for slot in settings.rows]

        measure_labels = [
            self._table_pivot_measure_header_label(measure) for measure in measures
        ]

        col_headers = []
        if col_slot:
            # Several measures must be named. A lone one is implied by its
            # column value, unless it is a share or carries a title — or the
            # widget says otherwise
            if len(measures) > 1:
                name_the_measure = True
            elif settings.measure_headers == "always":
                name_the_measure = True
            elif settings.measure_headers == "never":
                name_the_measure = False
            else:
                name_the_measure = any(
                    measure.show_values_as != "absolute"
                    or measure.title
                    or measure.comparison != "none"
                    for measure in measures
                )

            for col_key in col_keys:
                display_val = self._get_display_value(
                    col_raw_data[col_key], col_slot, col_display
                )
                if not name_the_measure:
                    col_headers.append([display_val])
                    continue

                # [column_value, measure_label] creates 2-level header
                # Frontend should render column_value with colspan=num_measures
                for measure_label in measure_labels:
                    col_headers.append([display_val, measure_label])
        else:
            # No columns: show meaningful measure headers (e.g., "Sum: Amount" or "Count")
            col_headers = [[measure_label] for measure_label in measure_labels]

        return row_headers, col_headers, measure_labels

    def _table_pivot_measure_total_axes(self, measure):
        """Along which axes a measure can be totalled.

        A percentage of a base adds up along that base only, to 100%; along
        the other axis it reads a number that means nothing. A share of the
        whole table adds up both ways, a share of the parent group neither
        (down a column every group reads 100% again).

        :return: (along_row, along_col)
        """
        mode = measure.show_values_as
        if mode == "pct_parent":
            return False, False
        if mode == "pct_row":
            return True, False
        if mode == "pct_col":
            return False, True
        return True, True

    def _table_pivot_totals_to_show(self, settings):
        """Which of the configured totals to show: an axis along which no
        measure has a total would be a column or row of blanks, and the
        columns' totals would repeat the only row of a table without row
        dimensions.

        :return: (show_row_totals, show_col_totals)
        """
        axes = [
            self._table_pivot_measure_total_axes(measure)
            for measure in settings.measures
        ]
        show_row = settings.show_row_totals and any(a[0] for a in axes)
        show_col = (
            settings.show_col_totals and bool(settings.rows) and any(a[1] for a in axes)
        )
        return show_row, show_col

    def _table_pivot_totals(self, matrix_rows, num_cols, settings):
        """The totals of a pivot, each measure on its own: a row's total of
        each measure, each column's total, and the grand total of each
        measure where the two meet.

        A measure is totalled only along the axes where that means something;
        elsewhere its total is None, drawn blank. Column and grand totals are
        taken over the leaf rows: a subtotal row adds those up already. The
        grand total of a percentage is the whole table's share of itself,
        100%, or nothing on an empty base.

        :return: (row_totals, col_totals, grand_total, show_row, show_col)
            with one value per measure in each row total and in the grand
            total, one per column in the column totals
        """
        measures = settings.measures
        num_measures = len(measures)
        axes = [self._table_pivot_measure_total_axes(measure) for measure in measures]
        show_row, show_col = self._table_pivot_totals_to_show(settings)
        leaf_rows = [
            row for row in matrix_rows if not row["hierarchy_meta"].get("is_subtotal")
        ]

        def combined(values):
            return round(sum(values), 2)

        row_totals = []
        if show_row:
            for row in matrix_rows:
                row_totals.append(
                    [
                        (
                            combined(row["cells"][index::num_measures])
                            if along_row
                            else None
                        )
                        for index, (along_row, _along_col) in enumerate(axes)
                    ]
                )

        col_totals = []
        if show_col:
            for col_idx in range(num_cols):
                _along_row, along_col = axes[col_idx % num_measures]
                col_totals.append(
                    combined(
                        row["cells"][col_idx]
                        for row in leaf_rows
                        if col_idx < len(row["cells"])
                    )
                    if along_col
                    else None
                )

        grand_total = []
        if show_row and show_col:
            for index, (along_row, along_col) in enumerate(axes):
                if not (along_row or along_col):
                    grand_total.append(None)
                elif measures[index].show_values_as != "absolute":
                    base = sum(
                        value
                        for row in leaf_rows
                        for value in row["cells_absolute"][index::num_measures]
                    )
                    grand_total.append(100.0 if base else 0.0)
                else:
                    grand_total.append(
                        combined(
                            value
                            for row in leaf_rows
                            for value in row["cells"][index::num_measures]
                        )
                    )

        return row_totals, col_totals, grand_total, show_row, show_col

    def _table_pivot_apply_percentages(self, matrix_rows, col_keys, measures, data_map):
        """Rewrite the cells of percentage measures as a share of their base.

        Denominators are summed from ``data_map``, i.e. over leaf groups only,
        so a share depends neither on which totals the widget displays nor on
        subtotal rows. Absolute values stay in ``cells_absolute``.

        The parent group of a row is the row group one level up, in the same
        column: a top-level row's parent is the column itself, so with a
        single row dimension this mode reads as the share of the column.

        Mutates ``matrix_rows`` in place.
        """
        modes = [measure.show_values_as for measure in measures]
        if all(mode == "absolute" for mode in modes):
            return

        num_measures = len(measures)
        # Without a column dimension data_map keys the single column as None
        col_positions = list(col_keys) if col_keys else [None]

        col_denominators = defaultdict(float)
        total_denominators = defaultdict(float)
        # Every prefix of a row key, down to the empty one (the column total)
        group_denominators = defaultdict(float)
        for (row_key, col_key, measure_idx), value in data_map.items():
            col_denominators[(col_key, measure_idx)] += value
            total_denominators[measure_idx] += value
            for depth in range(len(row_key) + 1):
                group_denominators[(row_key[:depth], col_key, measure_idx)] += value

        for row in matrix_rows:
            cells = row["cells"]
            row["cells_absolute"] = list(cells)
            parent_key = tuple(row["hierarchy_meta"]["group_key"][:-1])

            row_denominators = defaultdict(float)
            for index, value in enumerate(cells):
                row_denominators[index % num_measures] += value

            for index, value in enumerate(cells):
                measure_idx = index % num_measures
                mode = modes[measure_idx]
                if mode == "absolute":
                    continue
                if mode == "pct_col":
                    col_key = col_positions[index // num_measures]
                    denominator = col_denominators[(col_key, measure_idx)]
                elif mode == "pct_row":
                    denominator = row_denominators[measure_idx]
                elif mode == "pct_parent":
                    col_key = col_positions[index // num_measures]
                    denominator = group_denominators[(parent_key, col_key, measure_idx)]
                else:
                    denominator = total_denominators[measure_idx]
                # An empty base has no share to report
                cells[index] = (
                    round(value / denominator * 100, 2) if denominator else 0.0
                )

    def get_widget_data(self):
        if self._table_is("pivot"):
            return self._table_pivot_data()
        return super().get_widget_data()

    def _table_pivot_data(self):
        """
        Multi-dimensional pivot table with hierarchical rows and multiple measures.

        Pivot tables inherently require building cross-tabulated data structures from
        linear read_group results. This method orchestrates that transformation.

        TODO Some Performance opportunities (not implemented to avoid over-engineering):
        look into these only if performance is an issue:
        - Memoize read_group calls
        - Lazy row generation
        """
        self.ensure_one()

        # An unsaved widget's preview has not been through the checks
        self._table_pivot_check_shares()
        self._table_pivot_check_comparison()
        settings = self._table_pivot_settings()
        row_slots, col_slot = settings.rows, settings.column
        measures = settings.measures
        base_domain = self._build_domain()
        target_model = self.env[self.model_name]

        (
            groups,
            late_rows,
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        ) = self._table_pivot_read(target_model, base_domain, settings.for_period(None))
        # The records the rows and the columns are ranked over: every
        # period's
        rank_domain = base_domain
        compared_maps = {}
        for period in settings.compared_periods:
            compared_domain = expression.AND(
                [self._period_domain(period), self._build_custom_domain()]
            )
            (
                found,
                found_late,
                rows,
                cols,
                compared_maps[period],
                rows_raw,
                cols_raw,
            ) = self._table_pivot_read(
                target_model, compared_domain, settings.for_period(period)
            )
            groups += found
            rank_domain = expression.OR([rank_domain, compared_domain])
            # The other period's rows and columns are the table's too: left
            # out, that period's totals would miss their figures
            new_rows = [keys for keys in rows if keys not in row_raw_data]
            late_rows = late_rows or found_late or bool(new_rows)
            for keys in new_rows:
                row_key_tuples.append(keys)
                row_raw_data[keys] = rows_raw[keys]
            for key in cols:
                if key not in col_raw_data:
                    col_keys.append(key)
                    col_raw_data[key] = cols_raw[key]
        if not row_slots and not row_key_tuples:
            # The one row there is stands without records too: its measures
            # are the table's lines
            row_key_tuples.append(())
            row_raw_data[()] = []
        data_map = self._table_pivot_compare(measures, data_map, compared_maps)
        if late_rows:
            # The rows read after the main query would come after all the
            # rest
            ranks = [
                (
                    slot_rank(target_model, rank_domain, slot)
                    if slot.groups_policy in ("found", "listed_found")
                    else {}
                )
                for slot in row_slots
            ]
            # A listed group the data has nothing for stops at its own level:
            # its key is shorter than the rows' slots
            row_key_tuples.sort(
                key=lambda keys: [
                    rank.get(key, len(rank))
                    for rank, key in zip(ranks, keys, strict=False)
                ]
            )
        row_ranges = [slot.date_ranges(groups) for slot in row_slots]
        col_ranges = col_slot.date_ranges(groups) if col_slot else {}
        # Under another dimension, a date's empty intervals would be repeated
        # under each of its groups
        if len(row_slots) == 1:
            row_slot = row_slots[0]
            filled = self._empty_date_groups(
                target_model, row_slot, row_ranges[0], settings
            )
            for group in filled:
                raw = group[row_slot.groupby]
                row_key_tuples.append((group_key(raw),))
                row_raw_data[row_key_tuples[-1]] = [raw]
            if filled:
                in_time = time_order(row_ranges[0])
                row_key_tuples.sort(key=lambda keys: in_time(keys[0]))
        row_key_tuples = arrange_keys(row_key_tuples, row_raw_data, row_slots)
        if col_slot:
            # The query sorts by the rows first
            rank = slot_rank(target_model, rank_domain, col_slot)
            col_keys.sort(key=lambda key: rank.get(key, len(rank)))
            filled = self._empty_date_groups(
                target_model, col_slot, col_ranges, settings
            )
            for group in filled:
                raw = group[col_slot.groupby]
                col_keys.append(group_key(raw))
                col_raw_data[col_keys[-1]] = raw
            if filled:
                col_keys.sort(key=time_order(col_ranges))
            col_keys, col_raw_data = arrange_flat_keys(col_keys, col_raw_data, col_slot)

        # Each slot's display field, read once for all its records
        row_display = [
            self._read_display_values(
                slot,
                (raws[level] for raws in row_raw_data.values() if len(raws) > level),
            )
            for level, slot in enumerate(row_slots)
        ]
        col_display = (
            self._read_display_values(col_slot, col_raw_data.values())
            if col_slot
            else {}
        )

        row_headers, col_headers, measure_labels = self._table_pivot_build_headers(
            settings, col_keys, col_raw_data, col_display
        )

        # Build matrix rows - always use hierarchical mode
        matrix_rows = self._table_pivot_build_hierarchical_rows(
            row_key_tuples,
            row_raw_data,
            settings,
            row_ranges,
            row_display,
            col_keys,
            data_map,
        )

        # Before the totals below, so a total along a share's own base reads 100%
        self._table_pivot_apply_percentages(matrix_rows, col_keys, measures, data_map)

        (
            row_totals,
            col_totals,
            grand_total,
            show_row_totals,
            show_col_totals,
        ) = self._table_pivot_totals(matrix_rows, len(col_headers), settings)
        row_totals, col_totals, grand_total = self._table_pivot_settle_cells(
            matrix_rows, row_totals, col_totals, grand_total
        )

        self._table_pivot_blank_zero_cells(matrix_rows, measures)

        # Prepare raw column values for drill-down (parallel to col_keys)
        col_raw_values = []
        if col_keys:
            for col_key in col_keys:
                raw_val = col_raw_data.get(col_key, False)
                col_raw_values.append(drill_value(raw_val, col_ranges))

        return {
            "type": "pivot_table",
            "row_headers": row_headers,
            "col_headers": col_headers,
            "rows": matrix_rows,
            "row_totals": row_totals,
            "col_totals": col_totals,
            "grand_total": grand_total,
            "show_row_totals": show_row_totals,
            "show_col_totals": show_col_totals,
            "header_orientation": settings.header_orientation,
            "row_label_width": settings.row_label_width,
            # Only how the table is drawn: the figures keep their order
            "measures_in": settings.measures_in,
            # Named in the Excel export's file name
            "model_name": self.model_name,
            # Each column's group, as its drill-down reads it
            "col_raw_values": col_raw_values,
            "measure_count": len(measures),
            "measure_formats": [measure.formatting for measure in measures],
            # Headers of the Total column, one per measure
            "measure_labels": measure_labels,
        }

    def _table_pivot_read(self, model, base_domain, settings):
        """The figures of one period's records, as the table keys them.

        :param base_domain: the widget's domain over the period, before the
            slots keep their listed values
        :param settings: the settings of the period's queries
            (`PivotSettings.for_period`)
        :return: (groups, late rows, row keys, column keys, data_map, row raw
            values, column raw values); late rows tells whether groups were
            read after the main query, whose rows it would not have sorted
        """
        measures, slots = settings.measures, settings.slots
        groupby, measure_specs = settings.groupby, settings.measure_specs
        # In the domain rather than filtered afterwards, so shares, totals
        # and record counts see only the kept rows
        domain = expression.AND([base_domain, listed_groups_domain(slots)])

        # Order by groupby fields for chronological sorting
        # For date:month, date:quarter, etc., Odoo sorts by the underlying date
        orderby = ",".join(groupby)
        groups = model.read_group(
            domain,
            fields=measure_specs,
            groupby=groupby,
            orderby=orderby,
            lazy=False,
        )
        main_count = len(groups)
        groups += others_groups(model, base_domain, measure_specs, slots)
        # One query per condition, for every measure naming it
        by_condition = {}
        for index, measure in enumerate(measures):
            if measure.filtered and not measure.distinct:
                by_condition.setdefault(repr(measure.condition), []).append(index)
        filtered_groups = []
        for indexes in by_condition.values():
            condition = measures[indexes[0]].condition
            specs = ["__count"]
            for index in indexes:
                specs += measures[index].specs(index)
            found = model.read_group(
                expression.AND([domain, condition]),
                fields=specs,
                groupby=groupby,
                lazy=False,
            )
            found += others_groups(
                model, expression.AND([base_domain, condition]), specs, slots
            )
            filtered_groups.append((indexes, found))

        (
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        ) = self._table_pivot_parse_groups(groups, settings, filtered_groups)
        data_map.update(self._table_pivot_distinct_cells(model, base_domain, settings))
        return (
            groups,
            len(groups) > main_count,
            row_key_tuples,
            col_keys,
            data_map,
            row_raw_data,
            col_raw_data,
        )

    def _table_pivot_compare(self, measures, data_map, compared_maps):
        """The figures of each measure: the period shown's, the compared
        period's, or the two as a ``Change``.

        :param data_map: the figures of the period shown
        :param compared_maps: the figures of each period compared with, by
            its bounds
        :return: the table's ``data_map``
        """
        if not compared_maps:
            return data_map
        figures = {}
        for cell in set(data_map).union(*compared_maps.values()):
            measure = measures[cell[2]]
            if measure.comparison == "none":
                if cell in data_map:
                    figures[cell] = data_map[cell]
                continue
            compared = compared_maps[measure.compared_with]
            if measure.comparison == "previous":
                if cell in compared:
                    figures[cell] = compared[cell]
                continue
            figures[cell] = Change(
                measure.comparison == "change",
                data_map.get(cell, 0),
                compared.get(cell, 0),
            )
        return figures

    def _table_pivot_build_hierarchy_tree(self, row_key_tuples):
        """
        Build hierarchical tree from flat row keys.

        Tree structure enables efficient subtotal calculation at each grouping level
        and natural parent-child traversal for hierarchical display.

        Note:
            row_key_tuples is already sorted (by Odoo's orderby parameter in read_group).
            Don't re-sort here to preserve chronological ordering for date fields.

        Example:
            [('Brazil', 'Bob'), ('Brazil', 'Alice'), ('USA', 'John')]
            -> {'Brazil': {children: {'Bob': {}, 'Alice': {}}}, 'USA': {children: {'John': {}}}}
        """
        tree = {}
        for key_tuple in row_key_tuples:
            current = tree
            for i, value in enumerate(key_tuple):
                if value not in current:
                    current[value] = {
                        "children": {},
                        "child_keys": [],
                        "full_key": key_tuple[: i + 1],
                    }
                if i == len(key_tuple) - 1:
                    current[value]["child_keys"].append(key_tuple)
                else:
                    current = current[value]["children"]
        return tree

    def _table_pivot_calculate_subtotal(self, child_keys, col_keys, measures, data_map):
        """Calculate subtotal cells for a group by summing all child rows."""
        subtotal_cells = []
        num_measures = len(measures)

        if col_keys:
            for col_key in col_keys:
                for measure_idx in range(num_measures):
                    total = sum(
                        data_map.get(
                            (child_key, col_key, measure_idx),
                            measures[measure_idx].empty,
                        )
                        for child_key in child_keys
                    )
                    subtotal_cells.append(round(total, 2))
        else:
            for measure_idx in range(num_measures):
                total = sum(
                    data_map.get(
                        (child_key, None, measure_idx), measures[measure_idx].empty
                    )
                    for child_key in child_keys
                )
                subtotal_cells.append(round(total, 2))

        return subtotal_cells

    def _table_pivot_collect_leaf_keys(self, node):
        """
        Recursively collect all leaf key tuples under this node.

        Subtotals must include nested levels (e.g., "Brazil" total includes
        all salespeople under Brazil, not just immediate children).
        """
        leaf_keys = []
        if node["child_keys"]:
            leaf_keys.extend(node["child_keys"])
        for child in node["children"].values():
            leaf_keys.extend(self._table_pivot_collect_leaf_keys(child))
        return leaf_keys

    def _table_pivot_process_hierarchy_node(
        self,
        node_dict,
        parent_labels,
        indent_level,
        hierarchical_rows,
        row_raw_data,
        settings,
        row_ranges,
        row_display,
        col_keys,
        data_map,
    ):
        """
        Recursively process tree nodes to build hierarchical rows.

        ``row_ranges`` and ``row_display`` are each row slot's date intervals
        and display field values, in the order of the slots.

        Recursive logic is clearer as a named method rather than a nested function,
        and can be tested independently.

        Note:
            node_dict preserves insertion order (Python 3.7+), which matches Odoo's
            orderby sorting from read_group. Don't re-sort the keys.
        """
        row_slots, measures = settings.rows, settings.measures
        for key in node_dict.keys():
            node = node_dict[key]

            if node["children"]:
                all_leaf_keys = self._table_pivot_collect_leaf_keys(node)
                subtotal_cells = self._table_pivot_calculate_subtotal(
                    all_leaf_keys, col_keys, measures, data_map
                )

                sample_raw = row_raw_data[all_leaf_keys[0]]
                display_label = self._get_display_value(
                    sample_raw[indent_level],
                    row_slots[indent_level],
                    row_display[indent_level],
                )
                row_labels = parent_labels + [display_label]
                row_labels.extend([""] * (len(row_slots) - len(row_labels)))

                hierarchical_rows.append(
                    {
                        "id": f"subtotal_{len(hierarchical_rows)}",
                        "row_labels": row_labels,
                        "cells": subtotal_cells,
                        "hierarchy_meta": {
                            "level": indent_level,
                            "is_subtotal": True,
                            "group_key": list(node["full_key"]),
                        },
                    }
                )

                self._table_pivot_process_hierarchy_node(
                    node["children"],
                    parent_labels + [display_label],
                    indent_level + 1,
                    hierarchical_rows,
                    row_raw_data,
                    settings,
                    row_ranges,
                    row_display,
                    col_keys,
                    data_map,
                )
            else:
                row_key_tuple = node["child_keys"][0]
                raw_values = row_raw_data[row_key_tuple]

                # Parent values already shown in subtotal rows - leave empty
                # to avoid repetition in the hierarchy display. A listed
                # group the data has nothing for stops at its own level.
                row_labels = []
                for idx in range(len(row_slots)):
                    if idx < indent_level or idx >= len(raw_values):
                        row_labels.append("")
                    else:
                        display_val = self._get_display_value(
                            raw_values[idx],
                            row_slots[idx],
                            row_display[idx],
                        )
                        row_labels.append(display_val)

                cells = []
                num_measures = len(measures)
                if col_keys:
                    for col_key in col_keys:
                        for measure_idx in range(num_measures):
                            val = data_map.get(
                                (row_key_tuple, col_key, measure_idx),
                                measures[measure_idx].empty,
                            )
                            cells.append(val)
                elif not settings.column:
                    for measure_idx in range(num_measures):
                        val = data_map.get(
                            (row_key_tuple, None, measure_idx),
                            measures[measure_idx].empty,
                        )
                        cells.append(val)

                # Store raw values for drill-down (preserve tuples as lists for JSON)
                raw_values_list = [
                    drill_value(raw, ranges)
                    for raw, ranges in zip(raw_values, row_ranges, strict=False)
                ]

                hierarchical_rows.append(
                    {
                        "id": len(hierarchical_rows),
                        "row_labels": row_labels,
                        "cells": cells,
                        "raw_values": raw_values_list,  # Store raw values for drill-down
                        "hierarchy_meta": {
                            "level": indent_level,
                            "is_subtotal": False,
                            "group_key": list(row_key_tuple),
                        },
                    }
                )

    def _table_pivot_build_hierarchical_rows(
        self,
        row_key_tuples,
        row_raw_data,
        settings,
        row_ranges,
        row_display,
        col_keys,
        data_map,
    ):
        """Build hierarchical rows with subtotals at each dimension level;
        without dimensions, one row of every record, keyed ``()``."""
        hierarchical_rows = []
        if settings.rows:
            tree = self._table_pivot_build_hierarchy_tree(row_key_tuples)
        else:
            tree = {
                key: {"children": {}, "child_keys": [key]} for key in row_key_tuples
            }

        self._table_pivot_process_hierarchy_node(
            tree,
            [],
            0,
            hierarchical_rows,
            row_raw_data,
            settings,
            row_ranges,
            row_display,
            col_keys,
            data_map,
        )

        return hierarchical_rows

    # -------------------------------------------------------------------------
    # FROM A VIEW
    # -------------------------------------------------------------------------

    @api.model
    def _table_pivot_vals_from_view(self, model, context):
        rows = context.get("pivot_row_groupby") or []
        cols = context.get("pivot_column_groupby") or []
        if len(cols) > 1:
            raise exceptions.UserError(
                self.env._(
                    "A pivot table has one column field: group the columns by one field."
                )
            )
        fields_of = self.env["ir.model.fields"]
        vals = {
            "widget_type": "table",
            "table_mode": "pivot",
            "pivot_dimension_ids": [],
            "pivot_measure_ids": [],
        }
        for sequence, spec in enumerate(rows, start=1):
            field_name, interval = self._split_groupby_spec(spec)
            vals["pivot_dimension_ids"].append(
                (
                    0,
                    0,
                    {
                        "sequence": sequence,
                        "field_id": fields_of._get(model, field_name).id,
                        "date_granularity": interval,
                    },
                )
            )
        if cols:
            field_name, interval = self._split_groupby_spec(cols[0])
            vals["pivot_col_field_id"] = fields_of._get(model, field_name).id
            vals["pivot_col_date_granularity"] = interval
        for sequence, measure_name in enumerate(
            context.get("pivot_measures") or ["__count"], start=1
        ):
            measure, aggregation = self._measure_from_view(model, measure_name)
            vals["pivot_measure_ids"].append(
                (
                    0,
                    0,
                    {
                        "sequence": sequence,
                        "field_id": measure,
                        "aggregation": aggregation,
                    },
                )
            )
        return vals

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    def _dashboard_drilldown_action(self, target):
        """The records of a pivot table's cell, as its measure counts them,
        each group as the table's data carry it (``row_values``,
        ``col_value``, ``measure_idx``)."""
        if not self._table_is("pivot"):
            return super()._dashboard_drilldown_action(target)
        settings = self._table_pivot_settings()
        # A subtotal's row carries the values of its outer dimensions only
        clicked = list(zip(settings.rows, target["row_values"], strict=False))
        if settings.column and target.get("col_value") is not None:
            clicked.append((settings.column, target["col_value"]))
        domains = [group_domain(slot.field_name, value) for slot, value in clicked]
        measure_idx = target.get("measure_idx", 0)
        period_domain = None
        if 0 <= measure_idx < len(settings.measures):
            measure = settings.measures[measure_idx]
            # A measure with a condition opens the records it matches
            domains.append(measure.condition or [])
            # A compared figure, the records of the period it is read from;
            # a change, those of both periods
            if measure.comparison != "none":
                period_domain = self._period_domain(measure.compared_with)
                if measure.comparison != "previous":
                    period_domain = expression.OR(
                        [self._build_period_domain(), period_domain]
                    )
        return self._records_action(
            expression.AND(domains), period_domain=period_domain
        )

    def _dataset_view(self):
        """A pivot with the table's rows, column and measures."""
        if not self._table_is("pivot"):
            return super()._dataset_view()
        settings = self._table_pivot_settings()
        context = {
            "pivot_row_groupby": [slot.groupby for slot in settings.rows],
            "pivot_column_groupby": (
                [settings.column.groupby] if settings.column else []
            ),
            "pivot_measures": [measure.field_name for measure in settings.measures],
        }
        return "pivot", context, settings.slots
