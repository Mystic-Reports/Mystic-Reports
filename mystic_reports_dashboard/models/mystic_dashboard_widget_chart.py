from dataclasses import replace

from odoo import api, exceptions, fields, models
from odoo.osv import expression

from ..tools.aggregates import AGGREGATIONS, settle
from ..tools.date_groups import DATE_INTERVALS, time_order
from ..tools.drilldown import drill_value, group_domain
from ..tools.listed_groups import (
    GROUP_SET_HELP,
    GROUPS_POLICIES,
    GROUPS_POLICY_HELP,
    OTHERS_LABEL_HELP,
    arrange_flat_keys,
    check_groups_configuration,
    group_key,
    listed_groups_domain,
    others_groups,
    slot_rank,
)
from ..tools.settings import ChartSettings, ListedGroup, Measure


class MysticDashboardWidgetChart(models.Model):
    """A chart's configuration and figures: its axes, series and display
    options; its groups read with ``read_group``, the top N and the Others,
    the dates without records, and the datasets Chart.js draws."""

    # A file per type of widget (`mystic.dashboard.widget`)
    # pylint: disable-next=consider-merging-classes-inherited
    _inherit = "mystic.dashboard.widget"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    chart_type = fields.Selection(
        [
            ("bar", "Bar Chart"),
            ("line", "Line Chart"),
            ("pie", "Pie Chart"),
        ],
        default="bar",
    )

    # Only how the bars are drawn: the figures are the same
    bar_orientation = fields.Selection(
        [
            ("vertical", "Vertical"),
            ("horizontal", "Horizontal"),
        ],
        string="Orientation",
        default="vertical",
        help="Horizontal bars leave room for long category names and suit rankings.",
    )

    # Chart X-Axis Configuration
    x_axis_field_id = fields.Many2one(
        "ir.model.fields",
        string="X-Axis Field",
        domain="[('id', 'in', groupable_field_ids)]",
        help="Primary grouping dimension (categories, dates, or numeric values)",
        ondelete="cascade",
    )

    x_axis_relation_model_id = fields.Many2one(
        "ir.model",
        compute="_compute_relation_models",
        store=True,
        help="The model the X-axis field refers to, when it is relational",
    )

    x_axis_display_field_id = fields.Many2one(
        "ir.model.fields",
        string="X-Axis Display Field",
        domain="[('model_id', '=', x_axis_relation_model_id), "
        "('ttype', 'in', ['char', 'text', 'selection']), ('store', '=', True)]",
        help="Field of the related record to label the categories with, "
        "instead of its display name",
        ondelete="set null",
    )

    x_axis_field_type = fields.Selection(
        related="x_axis_field_id.ttype",
        string="X-Axis Field Type",
        readonly=True,
    )

    x_axis_groups_policy = fields.Selection(
        GROUPS_POLICIES,
        string="X-Axis Groups Shown",
        default="found",
        required=True,
        help=GROUPS_POLICY_HELP,
    )

    x_axis_others_label = fields.Char(
        string="X-Axis Others Label",
        help=OTHERS_LABEL_HELP,
    )

    x_axis_group_set_id = fields.Many2one(
        "dataviz.group.set",
        string="X-Axis Group Set",
        ondelete="restrict",
        help=GROUP_SET_HELP,
    )

    x_axis_type = fields.Selection(
        [
            ("category", "Category"),
            ("date", "Date/Time"),
            ("numeric", "Numeric"),
        ],
        string="X-Axis Type",
        compute="_compute_x_axis_type",
        store=True,
        help="Automatically determined from field type",
    )

    x_axis_interval = fields.Selection(
        DATE_INTERVALS,
        string="Date Interval",
        help="Grouping interval for date fields (X-axis)",
    )

    top_n = fields.Integer(
        default=0,
        help="Keep only the N categories with the highest values on a chart, "
        "highest first; 0 shows every category. Time axes are never cut.",
    )

    top_n_others = fields.Boolean(
        string="Group the rest as Others",
        help="Show the categories Top N leaves out as one last category, so "
        "the chart still describes the whole. Records with the field unset "
        "count among them.",
    )

    # Chart Y-Axis Configuration
    y_axis_measure_id = fields.Many2one(
        "ir.model.fields",
        string="Measure Field",
        domain="[('id', 'in', aggregatable_field_ids)]",
        help="Field to aggregate for Y-axis values (leave empty to count records)",
        ondelete="cascade",
    )

    y_axis_aggregation = fields.Selection(
        AGGREGATIONS,
        string="Aggregation Function",
        default="count",
        help="How to calculate Y-axis values (aggregates records grouped by X-axis)",
    )

    y_axis_decimals = fields.Selection(
        [
            ("0", "0"),
            ("1", "1"),
            ("2", "2"),
            ("3", "3"),
        ],
        string="Decimals",
        help="Digits after the decimal point of the values. Leave empty to "
        "print whole numbers as such and anything else with two.",
    )

    # Series/Grouping Configuration
    series_field_id = fields.Many2one(
        "ir.model.fields",
        string="Series/Group Field",
        domain="[('id', 'in', groupable_field_ids)]",
        help="Optional: Creates multiple series (lines) or stacks (bars)",
        ondelete="cascade",
    )

    series_relation_model_id = fields.Many2one(
        "ir.model",
        compute="_compute_relation_models",
        store=True,
        help="The model the series field refers to, when it is relational",
    )

    series_display_field_id = fields.Many2one(
        "ir.model.fields",
        domain="[('model_id', '=', series_relation_model_id), "
        "('ttype', 'in', ['char', 'text', 'selection']), ('store', '=', True)]",
        help="Field of the related record to name the series with, instead "
        "of its display name",
        ondelete="set null",
    )

    series_field_type = fields.Selection(
        related="series_field_id.ttype",
        string="Series Field Type",
        readonly=True,
    )

    series_groups_policy = fields.Selection(
        GROUPS_POLICIES,
        default="found",
        required=True,
        help=GROUPS_POLICY_HELP,
    )

    series_others_label = fields.Char(
        help=OTHERS_LABEL_HELP,
    )

    series_group_set_id = fields.Many2one(
        "dataviz.group.set",
        ondelete="restrict",
        help=GROUP_SET_HELP,
    )

    series_interval = fields.Selection(
        DATE_INTERVALS,
        string="Series Date Interval",
        help="Grouping interval for a date series: one series per day, week, "
        "month, quarter or year",
    )

    # Display options
    show_legend = fields.Boolean(default=True)

    legend_position = fields.Selection(
        [
            ("top", "Top"),
            ("bottom", "Bottom"),
            ("left", "Left"),
            ("right", "Right"),
        ],
        default="top",
    )

    show_grid = fields.Boolean(default=True)

    show_stacked = fields.Boolean(
        string="Stack Series",
        default=False,
        help="Stack series values on top of each other (requires Series field)",
    )

    show_stacked_100 = fields.Boolean(
        string="100% Stacked",
        default=False,
        help="Show each series as a share of its category, so every bar fills "
        "the full length (requires Stack Series)",
    )

    show_value_labels = fields.Boolean(
        string="Value Labels",
        default=False,
        help="Print each bar's value inside it. A bar too small to hold its "
        "label is left blank rather than drawn over its neighbours.",
    )

    x_axis_label = fields.Char(
        string="X-Axis Label",
        help="Title of the categories' axis: the side one on horizontal bars",
    )

    y_axis_label = fields.Char(
        string="Y-Axis Label",
        help="Title of the values' axis: the bottom one on horizontal bars",
    )

    # -------------------------------------------------------------------------
    # COMPUTES, ONCHANGES AND CHECKS
    # -------------------------------------------------------------------------

    @api.depends("x_axis_field_id", "x_axis_field_id.ttype")
    def _compute_x_axis_type(self):
        """Auto-detect axis type from field type"""
        for record in self:
            if not record.sudo().x_axis_field_id:
                record.x_axis_type = False
                continue

            field_type = record.sudo().x_axis_field_id.ttype

            if field_type in ("date", "datetime"):
                record.x_axis_type = "date"
            elif field_type in ("integer", "float", "monetary"):
                record.x_axis_type = "numeric"
            else:
                record.x_axis_type = "category"

    @api.depends("x_axis_field_id", "series_field_id")
    def _compute_relation_models(self):
        for record in self:
            record.x_axis_relation_model_id = record._relation_model(
                record.sudo().x_axis_field_id
            )
            record.series_relation_model_id = record._relation_model(
                record.sudo().series_field_id
            )

    @api.onchange("model_id")
    def _chart_reset_model_fields(self):
        """A new model: the chart's axis, measure and series name the old
        one's fields."""
        self.x_axis_field_id = False
        self.y_axis_measure_id = False
        self.series_field_id = False
        self._chart_reset_x_axis_groups()
        self._chart_reset_series_groups()

    @api.onchange("chart_type")
    def _onchange_chart_type(self):
        if self.chart_type == "pie":
            self.show_stacked = False
            self.show_stacked_100 = False
            self.show_value_labels = False
            self.series_field_id = False

    @api.onchange("x_axis_field_id")
    def _onchange_x_axis_field_id(self):
        self.x_axis_display_field_id = False
        self._chart_reset_x_axis_groups()

    @api.onchange("series_field_id")
    def _onchange_series_field_id(self):
        self.series_display_field_id = False
        if self.series_field_type not in ("date", "datetime"):
            self.series_interval = False
        self._chart_reset_series_groups()

    # Another field means other values: the group set belongs to the
    # previous one
    def _chart_reset_x_axis_groups(self):
        self.x_axis_groups_policy = "found"
        self.x_axis_group_set_id = False

    def _chart_reset_series_groups(self):
        self.series_groups_policy = "found"
        self.series_group_set_id = False

    @api.constrains("x_axis_field_id", "x_axis_groups_policy", "x_axis_group_set_id")
    def _check_x_axis_groups(self):
        for record in self:
            check_groups_configuration(
                self.env,
                record.sudo().x_axis_field_id,
                record.x_axis_groups_policy,
                record.x_axis_group_set_id,
            )

    @api.constrains("series_field_id", "series_groups_policy", "series_group_set_id")
    def _check_series_groups(self):
        for record in self:
            check_groups_configuration(
                self.env,
                record.sudo().series_field_id,
                record.series_groups_policy,
                record.series_group_set_id,
            )

    @api.onchange("x_axis_type")
    def _onchange_x_axis_type(self):
        """Clear interval when not a date field"""
        if self.x_axis_type != "date":
            self.x_axis_interval = False

    @api.onchange("y_axis_aggregation")
    def _onchange_y_axis_aggregation(self):
        """Clear measure field when switching to count"""
        if self.y_axis_aggregation == "count":
            self.y_axis_measure_id = False

    @api.constrains(
        "model_id",
        "widget_type",
        "chart_type",
        "x_axis_field_id",
        "x_axis_interval",
        "y_axis_measure_id",
        "y_axis_aggregation",
        "series_field_id",
    )
    def _check_chart_config(self):
        """Refuse a chart configuration the chart cannot be drawn from."""
        for record in self.filtered(lambda widget: widget.widget_type == "chart"):
            if not record.sudo().x_axis_field_id:
                raise exceptions.ValidationError(
                    self.env._("X-Axis Field is required for charts.")
                )

            if record.x_axis_type == "date" and not record.x_axis_interval:
                raise exceptions.ValidationError(
                    self.env._(
                        "Date Interval is required when using date fields on X-axis."
                    )
                )

            if (
                record.y_axis_aggregation != "count"
                and not record.sudo().y_axis_measure_id
            ):
                raise exceptions.ValidationError(
                    self.env._(
                        "Y-Axis Measure is required for %s aggregation.",
                        record.y_axis_aggregation,
                    )
                )

            if record.chart_type == "pie" and record.sudo().series_field_id:
                raise exceptions.ValidationError(
                    self.env._("Pie charts do not support Series/Group fields.")
                )

    @api.constrains(
        "model_id", "x_axis_field_id", "series_field_id", "y_axis_measure_id"
    )
    def _check_chart_selectable_fields(self):
        """Refuse an axis or a series field the chart cannot group by, or a
        measure field it cannot aggregate."""
        for record in self:
            record_sudo = record.sudo()
            record._validate_groupable(
                record_sudo.x_axis_field_id, self.env._("X-Axis")
            )
            record._validate_groupable(
                record_sudo.series_field_id, self.env._("Series/Group")
            )
            record._validate_aggregatable(record_sudo.y_axis_measure_id)

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

    def _chart_settings(self):
        """The chart's settings, from its fields."""
        self.ensure_one()
        self_sudo = self.sudo()
        series_field = self_sudo.series_field_id
        measure_field = self_sudo.y_axis_measure_id
        return ChartSettings(
            axis=self._slot(
                self_sudo.x_axis_field_id,
                self.x_axis_groups_policy,
                self_sudo.x_axis_group_set_id,
                self.x_axis_others_label,
                granularity=self.x_axis_type == "date" and self.x_axis_interval,
                display_field=self_sudo.x_axis_display_field_id,
            ),
            series=(
                self._slot(
                    series_field,
                    self.series_groups_policy,
                    self_sudo.series_group_set_id,
                    self.series_others_label,
                    # Monthly when none is chosen, as Odoo would group a date
                    # anyway
                    granularity=series_field.ttype in ("date", "datetime")
                    and (self.series_interval or "month"),
                    display_field=self_sudo.series_display_field_id,
                )
                if series_field
                else None
            ),
            # Read like a pivot measure, so folded groups add up exactly
            measure=(
                Measure(
                    aggregation=self.y_axis_aggregation,
                    field_name=measure_field.name,
                )
                if measure_field
                else Measure()
            ),
            chart_type=self.chart_type,
            # A time axis is a sequence, not a ranking
            top_n=self.top_n if self.x_axis_type != "date" else 0,
            top_n_others=self.top_n_others,
            stacked=self.show_stacked,
            stacked_100=self.show_stacked_100,
            show_value_labels=self.show_value_labels,
            show_empty_dates=self.show_empty_dates,
            period_bounds=self._empty_dates_period(),
        )

    def get_widget_data(self):
        if self.widget_type == "chart":
            return self._chart_data()
        return super().get_widget_data()

    def _chart_data(self):
        """The chart's labels and datasets, read and arranged as its
        settings (axis, series, measure) say."""
        self.ensure_one()

        if not self.sudo().model_id or not self.sudo().x_axis_field_id:
            return {"labels": [], "datasets": []}

        settings = self._chart_settings()
        x_key = settings.axis.groupby

        groupby = [x_key]
        orderby = x_key
        if settings.series:
            groupby.insert(0, settings.series.groupby)
            # By category first, so the categories come in their own order;
            # the series are ranked apart
            orderby = f"{x_key},{settings.series.groupby}"

        measure = settings.measure
        fields = ["__count"] + measure.specs(0)

        base_domain = self._build_domain()
        # In the domain rather than filtered afterwards, so shares and the
        # Others groups see only the kept records
        domain = expression.AND([base_domain, listed_groups_domain(settings.slots)])
        target_model = self.env[self.model_name]

        # As the user: the chart shows what they may see, never more
        groups = target_model.read_group(
            domain, fields, groupby, orderby=orderby, lazy=False
        )

        # Top N ranks the categories a policy has not already chosen. The
        # kept categories then act as the axis's listed groups, Others
        # included when asked for.
        if settings.top_n > 0 and settings.axis.groups_policy == "found":
            groups = self._chart_top_groups(groups, x_key, measure, settings.top_n)
            kept = []
            for group in groups:
                raw = group.get(x_key)
                if raw not in kept:
                    kept.append(raw)
            settings = replace(
                settings,
                axis=replace(
                    settings.axis,
                    listed=tuple(ListedGroup.of(raw) for raw in kept),
                    groups_policy=(
                        "listed_others" if settings.top_n_others else "listed"
                    ),
                ),
            )
        x_slot, series_slot = settings.axis, settings.series

        others = others_groups(target_model, base_domain, fields, settings.slots)
        groups += others

        x_ranges = x_slot.date_ranges(groups)
        series_ranges = series_slot.date_ranges(groups) if series_slot else {}
        # A pie has no slice to give a date without records
        filled = (
            self._empty_date_groups(target_model, x_slot, x_ranges, settings)
            if settings.chart_type != "pie"
            else []
        )
        if (
            not groups
            and not filled
            and not any(slot.listed for slot in settings.slots)
        ):
            return {"labels": [], "datasets": []}

        series_rank = (
            slot_rank(target_model, base_domain, series_slot) if series_slot else {}
        )
        # The Others series, read after the main query, would bring a
        # category no listed series has after all the rest
        x_rank = (
            slot_rank(target_model, base_domain, x_slot)
            if others and x_slot.groups_policy in ("found", "listed_found")
            else {}
        )
        # Side by side, a date without records would drop out of every group
        # unnoticed; stacked, or as a line, it would only add a legend entry
        # or a flat line
        filled_series = (
            self._empty_date_groups(target_model, series_slot, series_ranges, settings)
            if series_slot and settings.chart_type == "bar" and not settings.stacked
            else []
        )
        return self._chart_labels_and_datasets(
            groups,
            settings,
            x_rank,
            series_rank,
            x_ranges,
            series_ranges,
            filled,
            filled_series,
        )

    def _chart_top_groups(self, groups, x_key, measure, n):
        """The groups of the n categories with the largest values, largest
        first; with series, a category's value is taken over all of them."""
        totals = {}
        for group in groups:
            key = group_key(group.get(x_key))
            totals[key] = totals.get(key, 0) + measure.value(0, group)
        ranked = sorted(totals, key=lambda x: settle(totals[x]), reverse=True)
        rank = {x: position for position, x in enumerate(ranked[:n])}
        kept = [g for g in groups if group_key(g.get(x_key)) in rank]
        return sorted(kept, key=lambda g: rank[group_key(g.get(x_key))])

    def _chart_labels_and_datasets(
        self,
        groups,
        settings,
        x_rank,
        series_rank,
        x_ranges,
        series_ranges,
        filled=(),
        filled_series=(),
    ):
        """Labels and datasets from the groups: categories in display order
        (listed first, then found, then Others), one dataset per series in
        the same order, zeros where a category or series has no group.

        :param settings: the chart's, its axis's listed groups those top N
            kept
        :param x_rank: the rank of each category, from ``slot_rank``, or
            empty to keep the order of the groups
        :param series_rank: the rank of each series, from ``slot_rank``
        :param x_ranges: the intervals of the axis's date groups, from
            ``Slot.date_ranges``, the filled ones included
        :param series_ranges: likewise, of a date series
        :param filled: the groups of the dates on the axis no record falls
            on, from ``_empty_date_groups``
        :param filled_series: likewise, of the dates of a date series
        """
        x_slot, series_slot, measure = settings.axis, settings.series, settings.measure
        x_key = x_slot.groupby
        series_key = series_slot.groupby if series_slot else None

        values = {}
        x_order, x_raw = [], {}
        series_order, series_raw = [], {}
        for group in groups:
            raw_x = group.get(x_key, False)
            x_value, raw_x = x_slot.fold(raw_x)
            if x_value not in x_raw:
                x_order.append(x_value)
                x_raw[x_value] = raw_x
            series_value = None
            if series_slot:
                raw_series = group.get(series_key, False)
                series_value, raw_series = series_slot.fold(raw_series)
                if series_value not in series_raw:
                    series_order.append(series_value)
                    series_raw[series_value] = raw_series
            # Groups folded into one point add up
            point = (x_value, series_value)
            values[point] = values.get(point, 0) + measure.value(0, group)

        x_order.sort(key=lambda key: x_rank.get(key, len(x_rank)))
        if filled:
            for group in filled:
                x_value = group_key(group[x_key])
                x_order.append(x_value)
                x_raw[x_value] = group[x_key]
            x_order.sort(key=time_order(x_ranges))
        x_order, x_raw = arrange_flat_keys(x_order, x_raw, x_slot)
        x_display = self._read_display_values(x_slot, x_raw.values())
        result = {
            "labels": [
                self._get_display_value(x_raw[x], x_slot, x_display) for x in x_order
            ],
            "raw_x_values": [drill_value(x_raw[x], x_ranges) for x in x_order],
            "label_colors": [x_slot.colors.get(x) for x in x_order],
            "show_value_labels": settings.show_value_labels,
        }

        if not series_slot:
            result["datasets"] = [
                {"data": [settle(values.get((x, None), 0)) for x in x_order]}
            ]
            return result

        series_order.sort(key=lambda key: series_rank.get(key, len(series_rank)))
        if filled_series:
            for group in filled_series:
                series_value = group_key(group[series_key])
                series_order.append(series_value)
                series_raw[series_value] = group[series_key]
            series_order.sort(key=time_order(series_ranges))
        series_order, series_raw = arrange_flat_keys(
            series_order, series_raw, series_slot
        )
        series_display = self._read_display_values(series_slot, series_raw.values())
        datasets = [
            {
                "label": self._get_display_value(
                    series_raw[series], series_slot, series_display
                ),
                "data": [settle(values.get((x, series), 0)) for x in x_order],
                "raw_series_value": drill_value(series_raw[series], series_ranges),
                "color": series_slot.colors.get(series),
            }
            for series in series_order
        ]
        result.update(
            {
                "datasets": datasets,
                "stacked": settings.stacked,
            }
        )
        if settings.stacked and settings.stacked_100:
            self._chart_datasets_to_percent(datasets, len(x_order))
            result["value_format"] = "percent"
        return result

    def _chart_datasets_to_percent(self, datasets, label_count):
        """Rewrite dataset values as a share of their own x-axis category.

        Absolute values move to ``data_absolute``, which the tooltip shows
        alongside the share.
        """
        for dataset in datasets:
            dataset["data_absolute"] = list(dataset["data"])

        for index in range(label_count):
            total = sum(dataset["data_absolute"][index] for dataset in datasets)
            for dataset in datasets:
                value = dataset["data_absolute"][index]
                # An empty category has no share to report
                dataset["data"][index] = round(value / total * 100, 2) if total else 0.0

    # -------------------------------------------------------------------------
    # FROM A VIEW
    # -------------------------------------------------------------------------

    @api.model
    def _chart_vals_from_view(self, model, context):
        groupbys = context.get("graph_groupbys") or []
        if not groupbys:
            raise exceptions.UserError(
                self.env._(
                    "Group the graph by a field first: that is the chart's axis."
                )
            )
        if len(groupbys) > 2:
            raise exceptions.UserError(
                self.env._(
                    "A chart has an axis and one series: group by two fields at most."
                )
            )
        x_field, x_interval = self._split_groupby_spec(groupbys[0])
        vals = {
            "widget_type": "chart",
            "chart_type": context.get("graph_mode") or "bar",
            "x_axis_field_id": self.env["ir.model.fields"]._get(model, x_field).id,
            "x_axis_interval": x_interval,
            "show_stacked": bool(context.get("graph_stacked")) and len(groupbys) == 2,
        }
        if len(groupbys) == 2:
            series_field, series_interval = self._split_groupby_spec(groupbys[1])
            vals["series_field_id"] = (
                self.env["ir.model.fields"]._get(model, series_field).id
            )
            vals["series_interval"] = series_interval
        measure, aggregation = self._measure_from_view(
            model, context.get("graph_measure")
        )
        if aggregation == "count_distinct":
            raise exceptions.UserError(
                self.env._(
                    "A chart cannot count distinct records: add the view as a "
                    "pivot table."
                )
            )
        vals["y_axis_aggregation"] = aggregation
        vals["y_axis_measure_id"] = measure
        return vals

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    def _dashboard_sketch_kind(self):
        if self.widget_type == "chart":
            return "line" if self.chart_type == "line" else "bar"
        return super()._dashboard_sketch_kind()

    def _dashboard_drilldown_action(self, target):
        """The records of a chart's point: its group on the axis and, of a
        chart in series, its series', each as the chart's data carry it
        (``x_value``, ``series_value``)."""
        if self.widget_type != "chart":
            return super()._dashboard_drilldown_action(target)
        settings = self._chart_settings()
        clicked = [(settings.axis, target["x_value"])]
        if settings.series:
            clicked.append((settings.series, target.get("series_value")))
        return self._records_action(
            expression.AND(
                [
                    group_domain(slot.field_name, value)
                    for slot, value in clicked
                    if value is not None
                ]
            )
        )

    def _dataset_view(self):
        """A graph grouped and measured as the chart is."""
        if self.widget_type != "chart":
            return super()._dataset_view()
        settings = self._chart_settings()
        context = {
            "graph_mode": settings.chart_type,
            "graph_groupbys": [slot.groupby for slot in settings.slots],
        }
        if settings.measure.aggregation != "count":
            context["graph_measure"] = settings.measure.field_name
        return "graph", context, settings.slots
