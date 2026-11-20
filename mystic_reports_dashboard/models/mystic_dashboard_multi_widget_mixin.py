"""Data fetching and formatting logic for multi-source widgets."""

import logging
from datetime import date, datetime, time

from odoo import Command, fields, models

from odoo.addons.mystic_reports_dataviz.tools.date_groups import empty_date_groups

_logger = logging.getLogger(__name__)


class MysticDashboardMultiWidgetMixin(models.AbstractModel):
    """Mixin providing data fetching and Chart.js formatting for multi-source widgets.

    Each source is read as a chart of its values by date (`_source_chart`),
    for the dashboard's period or the widget's own; the sources are then
    lined up by period.
    """

    _name = "mystic.dashboard.multi.widget.mixin"
    _inherit = ["mystic.dashboard.period.mixin"]
    _description = "Multi-Widget Data Formatter Mixin"

    def get_widget_data(self):
        """Fetch and format data from all sources into Chart.js format.

        Returns:
            dict: Chart.js compatible data structure with aligned time-series
        """
        self.ensure_one()

        if not self.data_source_ids:
            return {
                "labels": [],
                "datasets": [],
                "error": "No data sources configured",
            }

        try:
            # Step 1: Collect all time periods across all sources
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

            # Step 2: Sort periods chronologically: they are keyed by their
            # first day, in ISO format
            sorted_periods = sorted(period_labels)

            # Step 3: Build datasets aligned to sorted periods
            # Chart.js renders datasets in order, with lower 'order' values on top
            # Strategy: bars get higher order (100+), lines get lower order (sequence)
            datasets = []
            for source in self.data_source_ids.sorted("sequence"):
                data = source_data.get(source.id, {})
                # A date the source has nothing for: zero, or no value
                gaps = source.empty_dates == "gap"
                missing = None if gaps else 0
                aligned_data = [data.get(period, missing) for period in sorted_periods]

                # Calculate order: bars rendered behind (100+), lines on top (sequence)
                # Among same type, earlier sequence = more important (lower order)
                if source.chart_type == "bar":
                    order = 100 + source.sequence
                else:  # line
                    order = source.sequence

                datasets.append(
                    {
                        "label": source.label,
                        "data": aligned_data,
                        "type": source.chart_type,
                        "order": order,
                        "backgroundColor": None,  # Will be set by frontend
                        "borderColor": None,
                        "borderWidth": 2,
                        # A line runs over the dates without a value
                        "spanGaps": gaps,
                        # Drill-down metadata
                        "source_id": source.id,
                        "raw_x_values": sorted_periods,  # Store raw period values
                    }
                )

            result = {
                "labels": [period_labels[period] for period in sorted_periods],
                "datasets": datasets,
                "stacked": False,  # Could be configurable later
            }

            return result

        except Exception as e:
            _logger.error("Failed to fetch multi-widget data: %s", e, exc_info=True)
            return {
                "labels": [],
                "datasets": [],
                "error": f"Failed to load data: {str(e)}",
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
        if data.get("error"):
            _logger.error("Source %s could not be read: %s", source.id, data["error"])
            return {}, {}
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

    def get_source_drilldown_action(self, source_id, x_value, x_label=None):
        """The records behind one source's value for one period, as the
        source's chart drills into them.

        :param source_id: one of this widget's sources
        :param x_value: the period's key, its first day in ISO format
        :param x_label: the period's label, for the title
        :return: dict, an ir.actions.act_window
        """
        self.ensure_one()
        source = self.data_source_ids.filtered(lambda s: s.id == source_id)
        chart = source and self._source_chart(source)
        if not chart:
            return {"error": "Data source not found"}
        # The period's bounds as the chart gives them, for the source's field
        groupby = f"{source.sudo().date_field_id.name}:{self.x_axis_interval}"
        start = datetime.combine(date.fromisoformat(x_value), time.min)
        (period,) = empty_date_groups(
            chart.env[chart.model_name], groupby, start, start
        )
        action = chart.get_chart_drilldown_action(period["__range"][groupby])
        action["name"] = f"{source.label} - {x_label or x_value}"
        return action
