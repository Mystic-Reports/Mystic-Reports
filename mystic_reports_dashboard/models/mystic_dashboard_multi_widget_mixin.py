"""Data fetching and formatting logic for multi-source widgets."""

import logging
from datetime import date, datetime, time, timedelta

from odoo import fields, models
from odoo.models import READ_GROUP_TIME_GRANULARITY
from odoo.osv import expression

from odoo.addons.mystic_reports_dataviz.tools.date_groups import empty_date_groups
from odoo.addons.mystic_reports_dataviz.tools.drilldown import drilldown_action
from odoo.addons.mystic_reports_utils.models.period_bounds_mixin import (
    PeriodBoundsMixin,
)

_logger = logging.getLogger(__name__)


class MysticDashboardMultiWidgetMixin(PeriodBoundsMixin, models.AbstractModel):
    """Mixin providing data fetching and Chart.js formatting for multi-source widgets."""

    _name = "mystic.dashboard.multi.widget.mixin"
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
            if self.show_empty_dates:
                period_labels = {
                    **self._range_period_labels(period_labels),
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
                aligned_data = [data.get(period, 0) for period in sorted_periods]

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
        """The source's values by period, and the periods' labels.

        A period is keyed by its first day in the user's timezone, in ISO
        format: sources on date and on datetime fields line up, and the keys
        sort in time.

        :param source: mystic.dashboard.multi.widget.data.source record
        :return: tuple of two dicts by period key: the values, the labels
        """
        # The configuration names fields a user may not read; the records
        # are read as the user
        config = source.sudo()
        if not config.model_id or not config.date_field_id:
            return {}, {}

        domain = self._source_domain(source)

        date_field = config.date_field_id
        groupby = f"{date_field.name}:{self.x_axis_interval}"
        if config.aggregation == "count":
            agg_field = "__count"
            aggregates = ["__count"]
        else:
            if not config.measure_field_id:
                _logger.warning(
                    "Source %s has non-count aggregation but no measure", source.id
                )
                return {}, {}
            agg_field = config.measure_field_id.name
            aggregates = [f"{agg_field}:{config.aggregation}"]

        # Grouped in the timezone the keys are read back in
        timezone = self._get_user_timezone()
        try:
            groups = (
                self.env[config.model_name]
                .with_context(tz=timezone.zone)
                .read_group(
                    domain=domain,
                    fields=aggregates,
                    groupby=[groupby],
                    orderby=groupby,
                    lazy=False,
                )
            )
        except Exception as e:
            _logger.error(
                "read_group failed for source %s (model: %s): %s",
                source.id,
                config.model_name,
                e,
            )
            return {}, {}

        values, labels = {}, {}
        for group in groups:
            # Odoo gives the period's bounds here, and its label in place of
            # the value
            bounds = group["__range"][groupby]
            if not bounds:
                # Records without a date
                continue
            key = self._period_key(bounds, date_field)
            values[key] = group.get(agg_field) or 0
            labels[key] = group[groupby]
        return values, labels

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

    def _range_period_labels(self, found):
        """The labels of every period of the widget's range, by key: the
        dashboard period up to now, records or not, and from the first period
        found to the last, which may lie later in the period than now.

        :param found: the labels of the periods found, by key
        """
        source = self.data_source_ids.sudo().filtered(
            lambda s: s.model_id and s.date_field_id
        )[:1]
        if not source:
            return {}
        config = self._dashboard_period_config()
        bounds = config and self._period_local_bounds(
            config["period"],
            config["custom_start"],
            config["custom_end"],
            config["filter_type"],
            config["period_id"],
        )
        moments = [
            datetime.combine(date.fromisoformat(key), time.min)
            for key in ((min(found), max(found)) if found else ())
        ]
        if bounds:
            now = self._utc_to_user_datetime(fields.Datetime.now())
            start = bounds[0]
            end = min(bounds[1] - timedelta(microseconds=1), now)
            if start <= end:
                moments += [start, end]
        if not moments:
            return {}
        # Labelled as the sources' periods are: grouped in the same timezone
        model = self.env[source.model_name].with_context(
            tz=self._get_user_timezone().zone
        )
        groupby = f"{source.date_field_id.name}:{self.x_axis_interval}"
        return {
            self._period_key(group["__range"][groupby], source.date_field_id): group[
                groupby
            ]
            for group in empty_date_groups(model, groupby, min(moments), max(moments))
        }

    def _source_domain(self, source):
        """A source's records: its filter, within the dashboard period."""
        domain = source._custom_domain()
        period = self._dashboard_period_config()
        if period:
            domain = expression.AND(
                [domain, self._build_period_domain_for_source(source, period)]
            )
        return domain

    def _build_period_domain_for_source(self, source, dashboard_period_config):
        """Build period domain for a specific data source.

        Args:
            source: mystic.dashboard.multi.widget.data.source record
            dashboard_period_config: Dict with period, custom_start, custom_end, filter_type

        Returns:
            list: Domain for date filtering
        """
        date_field_name = source.sudo().date_field_id.name
        date_field_type = source.sudo().date_field_id.ttype
        period_type = dashboard_period_config["period"]
        filter_type = dashboard_period_config.get("filter_type", "datetime")

        dates = self._get_normalized_period_bounds(
            period_type,
            dashboard_period_config.get("custom_start"),
            dashboard_period_config.get("custom_end"),
            filter_type,
            date_field_type,
            period_id=dashboard_period_config.get("period_id"),
        )

        if not dates:
            return []

        start_date, end_date = dates

        return [
            (date_field_name, ">=", start_date),
            (date_field_name, "<=", end_date),
        ]

    def get_source_drilldown_action(self, source_id, x_value, x_label=None):
        """The records behind one source's value for one period.

        :param source_id: one of this widget's sources
        :param x_value: the period's key, its first day in ISO format
        :param x_label: the period's label, for the title
        :return: dict, an ir.actions.act_window
        """
        self.ensure_one()
        source = self.data_source_ids.filtered(lambda s: s.id == source_id)
        if not source:
            return {"error": "Data source not found"}
        date_field = source.sudo().date_field_id

        domain = self._source_domain(source)

        start = datetime.combine(date.fromisoformat(x_value), time.min)
        first, last = self._field_bounds(
            (start, start + READ_GROUP_TIME_GRANULARITY[self.x_axis_interval]),
            date_field.ttype,
        )
        domain = expression.AND(
            [
                domain,
                [(date_field.name, ">=", first), (date_field.name, "<=", last)],
            ]
        )
        return drilldown_action(
            self.env,
            source.model_name,
            domain,
            f"{source.label} - {x_label or x_value}",
        )
