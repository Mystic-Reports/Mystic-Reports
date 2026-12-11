"""Multi-source dashboard widget for combining data from multiple models."""

from datetime import date, datetime, time

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.osv import expression

from ..tools.date_groups import DATE_INTERVALS, empty_date_groups
from ..tools.drilldown import drilldown_action, group_domain


class MysticDashboardMultiWidget(models.Model):
    """Dashboard widget combining multiple model data sources.

    Supports bar and line charts with mixed types (e.g., bars + lines).
    Each data source can specify its own model, measure, and chart type.

    Each source is read as a chart of its values by date (`_source_chart`),
    for the dashboard's period or the widget's own; the sources are then
    lined up by period.
    """

    _name = "mystic.dashboard.multi.widget"
    _inherit = [
        "mystic.dashboard.widget.mixin",
        "mystic.dashboard.period.mixin",
        "mystic.dashboard.palette.mixin",
    ]
    _description = "Multi-Source Dashboard Widget"
    _order = "sequence, id"
    _dashboard_kind = "multi"
    _dashboard_view_fields = [
        "name",
        "title",
        "note",
        "chart_type",
        "show_legend",
        "legend_position",
        "show_grid",
        "x_axis_label",
    ]

    name = fields.Char(string="Widget Name")

    sequence = fields.Integer(
        default=10,
    )

    # Each source is drawn as its own type: the widget's is what they make
    # together, which names it, draws its sketch and sets the chart's axes
    chart_type = fields.Selection(
        [
            ("bar", "Bar Chart"),
            ("line", "Line Chart"),
            ("mixed", "Mixed (Bar + Line)"),
        ],
        compute="_compute_chart_type",
    )

    x_axis_interval = fields.Selection(
        DATE_INTERVALS,
        string="Time Interval",
        required=True,
        default="month",
        help="Time granularity for X-axis grouping",
    )
    show_empty_dates = fields.Boolean(
        default=True,
        help="Show the dates without records too, as zero: every interval of "
        "the dashboard period up to now, or, without one, from the first "
        "date found to the last.",
    )

    show_legend = fields.Boolean(
        default=True,
    )

    legend_position = fields.Selection(
        [
            ("top", "Top"),
            ("bottom", "Bottom"),
            ("left", "Left"),
            ("right", "Right"),
        ],
        default="top",
    )

    show_grid = fields.Boolean(
        default=True,
    )

    x_axis_label = fields.Char(
        string="X-Axis Label",
    )

    data_source_ids = fields.One2many(
        "mystic.dashboard.multi.widget.data.source",
        "multi_widget_id",
        string="Data Sources",
        copy=True,
        help="Configure multiple data sources from different models",
    )

    @api.depends("data_source_ids.chart_type")
    def _compute_chart_type(self):
        for widget in self:
            types = set(widget.data_source_ids.mapped("chart_type"))
            if len(types) > 1:
                widget.chart_type = "mixed"
            else:
                widget.chart_type = types.pop() if types else False

    def _dashboard_view_data(self, palette):
        return {
            **super()._dashboard_view_data(palette),
            "palette": self._chart_palette(palette),
        }

    def _dashboard_placeholder_values(self, dashboard, now=None):
        """The period of its figures: its own, when it has one."""
        # Without, the period fields hold defaults that filter nothing
        if not self.override_dashboard_period:
            return super()._dashboard_placeholder_values(dashboard, now)
        return dashboard._placeholder_values(
            self._period_bounds(),
            self._period_name(self._period_config()),
            now,
        )

    def _dashboard_preview_data(self, dashboard):
        return {
            **super()._dashboard_preview_data(dashboard),
            "palette": self._chart_palette(dashboard._palette()),
        }

    def _dashboard_drilldown_action(self, target):
        """The records behind one source's value for one period, as the
        source's chart holds them: a source's point, ``source_id``,
        ``x_value`` (the period's key, its first day in ISO format) and
        ``x_label`` (the period's label, for the title).

        :raise UserError: for a source not of this widget, or without its
            model or date field yet
        """
        source = self.data_source_ids.filtered(lambda s: s.id == target["source_id"])
        chart = source and self._source_chart(source)
        if not chart:
            raise UserError(self.env._("Data source not found"))
        axis = chart._chart_settings().axis
        # The period's bounds as the chart gives them, for the source's field
        start = datetime.combine(date.fromisoformat(target["x_value"]), time.min)
        (period,) = empty_date_groups(
            chart.env[chart.model_name], axis.groupby, start, start
        )
        return drilldown_action(
            self.env,
            chart.model_name,
            expression.AND(
                [
                    chart._build_domain(),
                    group_domain(axis.field_name, period["__range"][axis.groupby]),
                ]
            ),
            f"{source.label} - {target.get('x_label') or target['x_value']}",
        )

    @api.model
    def _dashboard_new_widget_action(self, dashboard):
        action = super()._dashboard_new_widget_action(dashboard)
        action["name"] = self.env._("Add Multi-Source Widget")
        action["context"]["default_name"] = "New Multi-Source Widget"
        return action

    def _dashboard_sketch_kind(self):
        return "line" if self.chart_type == "line" else "bar"

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

    @api.private
    def get_widget_data(self):
        """The sources' values lined up by period, in time order, as a
        Chart.js chart of a dataset per source, and its value axes (``axes``:
        ``id``, ``position``, ``label``), in the order the sources first name
        them.

        :raise UserError: for a widget without sources
        """
        self.ensure_one()
        if not self.data_source_ids:
            raise UserError(self.env._("No data sources configured"))

        period_labels = {}
        source_data = {}
        for source in self.data_source_ids:
            values, labels = self._fetch_source_data(source)
            source_data[source.id] = values
            period_labels.update(labels)
        if self.show_empty_dates and period_labels:
            period_labels = {
                **self._labels_between(min(period_labels), max(period_labels)),
                **period_labels,
            }
        # Keyed by their first day, in ISO format: sorted, in time order
        sorted_periods = sorted(period_labels)

        axes = {}
        datasets = []
        for source in self.data_source_ids.sorted("sequence"):
            data = source_data[source.id]
            # An axis is its side and its label: the sources naming the same
            # one share its scale
            label = (source.y_axis_label or "").strip()
            axis = axes.setdefault(
                (source.y_axis_position, label),
                {
                    "id": f"y{len(axes) or ''}",
                    "position": source.y_axis_position,
                    "label": label,
                },
            )
            # A date the source has nothing for: zero, or no value
            gaps = source.empty_dates == "gap"
            missing = None if gaps else 0
            datasets.append(
                {
                    "label": source.label,
                    "data": [data.get(period, missing) for period in sorted_periods],
                    "type": source.chart_type,
                    # Chart.js draws a lower order on top: the bars behind,
                    # the lines over them, each in the sources' sequence
                    "order": (
                        100 + source.sequence
                        if source.chart_type == "bar"
                        else source.sequence
                    ),
                    # A line runs over the dates without a value
                    "spanGaps": gaps,
                    "yAxisID": axis["id"],
                    # What a drill-down names: the source and the period
                    "source_id": source.id,
                    "raw_x_values": sorted_periods,
                }
            )
        return {
            "labels": [period_labels[period] for period in sorted_periods],
            "datasets": datasets,
            "axes": list(axes.values()),
        }

    def _fetch_source_data(self, source):
        """The source's values by period, and the periods' labels, as the
        source's chart shows them.

        A period is keyed by its first day in the user's timezone, in ISO
        format: sources on date and on datetime fields line up, and the keys
        sort in time.

        :param source: mystic.dashboard.multi.widget.data.source record
        :return: tuple of two dicts by period key: the values, the labels
        """
        chart = self._source_chart(source)
        if not chart:
            return {}, {}
        data = chart.get_widget_data()
        if not data["labels"]:
            return {}, {}

        date_field = source.sudo().date_field_id
        values, labels = {}, {}
        for bounds, label, value in zip(
            data["raw_x_values"],
            data["labels"],
            data["datasets"][0]["data"],
            strict=True,
        ):
            # Records without a date
            if not bounds:
                continue
            key = self._period_key(bounds, date_field)
            values[key] = value
            labels[key] = label
        return values, labels

    def _source_chart(self, source):
        """The source as a chart of its values by date: an in-memory widget,
        read and drilled into as any other, so the source follows the same
        rules for the period, the dates without records and the drill-down.

        :param source: mystic.dashboard.multi.widget.data.source record
        :return: a mystic.dashboard.widget record, or None for a source
            without its model or date field yet
        """
        # The configuration names fields a user may not read; the records
        # are read as the user
        config = source.sudo()
        if not config.model_id or not config.date_field_id:
            return None
        # The dashboard's period, or the widget's own
        period = bool(self._dashboard_period_config()) or self.override_dashboard_period
        return (
            self.env["mystic.dashboard.widget"]
            # Grouped in the timezone the keys are read back in
            .with_context(tz=self._get_user_timezone().zone).new(
                {
                    "name": source.label,
                    "widget_type": "chart",
                    # Any but a pie, which fills in no dates
                    "chart_type": "bar",
                    "model_id": config.model_id.id,
                    "domain": config.domain,
                    "filter_ids": [Command.set(config.filter_ids.ids)],
                    "x_axis_field_id": config.date_field_id.id,
                    "x_axis_interval": self.x_axis_interval,
                    "y_axis_aggregation": config.aggregation,
                    "y_axis_measure_id": config.measure_field_id.id,
                    # Without a period, the chart would take its own default
                    "date_field_id": period and config.date_field_id.id,
                    # and the dates are filled from the first to the last of
                    # all the sources (`_labels_between`): one filling its own
                    # would be filled where they are too far apart to be.
                    # Never for a source leaving such dates out: the zeros
                    # would come back as its figures
                    "show_empty_dates": self.show_empty_dates
                    and period
                    and source.empty_dates == "zero",
                    # The widget's own period, which a Mystic period anchors
                    # on the dashboard's
                    **self._period_values(),
                }
            )
        )

    def _period_key(self, bounds, date_field):
        """The key of a period: its first day in the user's timezone, in ISO
        format.

        :param bounds: the period's, as Odoo gives them, in UTC for a
            datetime field
        :param date_field: the ir.model.fields record grouped by
        """
        if date_field.ttype == "date":
            first_day = fields.Date.from_string(bounds["from"])
        else:
            first_day = self._utc_to_user_datetime(
                fields.Datetime.from_string(bounds["from"])
            ).date()
        return first_day.isoformat()

    def _labels_between(self, first, last):
        """The labels of every period from the one keyed ``first`` to the one
        keyed ``last``, by key: the sources line up on all of them.
        """
        source = self.data_source_ids.sudo().filtered(
            lambda s: s.model_id and s.date_field_id
        )[:1]
        if not source:
            return {}
        # Labelled as the sources' periods are: grouped in the same timezone
        model = self.env[source.model_name].with_context(
            tz=self._get_user_timezone().zone
        )
        groupby = f"{source.date_field_id.name}:{self.x_axis_interval}"
        first, last = (
            datetime.combine(date.fromisoformat(key), time.min) for key in (first, last)
        )
        return {
            self._period_key(group["__range"][groupby], source.date_field_id): group[
                groupby
            ]
            for group in empty_date_groups(model, groupby, first, last)
        }
