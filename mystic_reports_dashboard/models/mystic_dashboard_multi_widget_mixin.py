"""Data fetching and formatting logic for multi-source widgets."""

import logging
from datetime import datetime

from odoo import models
from odoo.tools.safe_eval import safe_eval

_logger = logging.getLogger(__name__)


class MysticDashboardMultiWidgetMixin(models.AbstractModel):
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
            all_periods = set()
            source_data = {}

            for source in self.data_source_ids:
                data = self._fetch_source_data(source)
                source_data[source.id] = data
                all_periods.update(data.keys())

            # Step 2: Sort periods chronologically
            sorted_periods = sorted(all_periods)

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
                    }
                )

            # Step 4: Format labels for display
            labels = [self._format_period_label(p) for p in sorted_periods]

            result = {
                "labels": labels,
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
        """Fetch aggregated data for a single source.

        Args:
            source: mystic.dashboard.multi.widget.data.source record

        Returns:
            dict: Mapping of time period string -> aggregated value
        """
        if not source.model_id or not source.date_field_id:
            return {}

        # Build domain from source's custom domain string
        try:
            if source.domain and source.domain.strip():
                # Domain is stored as string, needs to be safely evaluated
                domain = safe_eval(source.domain)
            else:
                domain = []
        except Exception as e:
            _logger.warning("Invalid domain for source %s: %s", source.id, e)
            domain = []

        # Apply dashboard period filtering if configured in context
        dashboard_period = self.env.context.get("dashboard_period")
        if dashboard_period and source.date_field_id:
            period_domain = self._build_period_domain_for_source(
                source,
                {
                    "period": dashboard_period,
                    "custom_start": self.env.context.get("dashboard_custom_start"),
                    "custom_end": self.env.context.get("dashboard_custom_end"),
                    "filter_type": self.env.context.get(
                        "dashboard_filter_type", "datetime"
                    ),
                },
            )
            # Combine with existing domain
            from odoo.osv import expression

            domain = expression.AND([domain, period_domain])

        # Build groupby with time interval
        date_field = source.date_field_id.name
        groupby_key = f"{date_field}:{self.x_axis_interval}"

        # Build aggregation field
        if source.aggregation == "count":
            fields = ["__count"]
            agg_field = "__count"
        else:
            if not source.measure_field_id:
                _logger.warning(
                    "Source %s has non-count aggregation but no measure", source.id
                )
                return {}
            measure_name = source.measure_field_id.name
            fields = [f"{measure_name}:{source.aggregation}"]
            agg_field = measure_name

        try:
            # Execute read_group
            groups = self.env[source.model_name].read_group(
                domain=domain,
                fields=fields,
                groupby=[groupby_key],
                orderby=groupby_key,
                lazy=False,
            )

            # Extract period -> value mapping
            result = {}
            for group in groups:
                period_value = group.get(groupby_key)
                if period_value:
                    # Normalize period to string key
                    period_key = self._normalize_period(period_value)
                    agg_value = group.get(agg_field, 0)
                    result[period_key] = agg_value

            return result

        except Exception as e:
            _logger.error(
                "read_group failed for source %s (model: %s): %s",
                source.id,
                source.model_name,
                e,
            )
            return {}

    def _normalize_period(self, period_value):
        """Normalize period value from read_group to comparable string key.

        Args:
            period_value: Value from read_group (can be string, tuple, datetime)

        Returns:
            str: Normalized period key for sorting/comparison
        """
        if isinstance(period_value, tuple):
            # Odoo returns (key, label) tuple for date groupby
            return period_value[0] if period_value[0] else "Unknown"
        elif isinstance(period_value, datetime):
            return period_value.isoformat()
        elif isinstance(period_value, str):
            return period_value
        return str(period_value)

    def _format_period_label(self, period_key):
        """Format period key into human-readable label.

        Args:
            period_key: Normalized period string

        Returns:
            str: Display label for chart axis
        """
        # For now, return as-is
        # Could be enhanced to format dates nicely
        # e.g., "2024-01" -> "January 2024"
        return period_key

    def _build_period_domain_for_source(self, source, dashboard_period_config):
        """Build period domain for a specific data source.

        Args:
            source: mystic.dashboard.multi.widget.data.source record
            dashboard_period_config: Dict with period, custom_start, custom_end, filter_type

        Returns:
            list: Domain for date filtering
        """
        from odoo.addons.mystic_reports_utils.models.period_calculator import (
            PeriodCalculator,
        )

        date_field_name = source.date_field_id.name
        date_field_type = source.date_field_id.ttype
        period_type = dashboard_period_config["period"]
        filter_type = dashboard_period_config.get("filter_type", "datetime")

        # Calculate period dates
        dates = PeriodCalculator.get_period_dates(
            period_type,
            custom_start=dashboard_period_config.get("custom_start"),
            custom_end=dashboard_period_config.get("custom_end"),
        )

        if not dates:
            return []

        start_date, end_date = dates

        # Normalize bounds for date/datetime mismatch
        start_date, end_date = self._normalize_period_bounds(
            start_date, end_date, filter_type, date_field_type
        )

        return [
            (date_field_name, ">=", start_date),
            (date_field_name, "<=", end_date),
        ]

    def _normalize_period_bounds(self, start, end, filter_type, field_type):
        """Normalize period bounds to handle date/datetime mismatches.

        Args:
            start: Start datetime
            end: End datetime
            filter_type: 'date' or 'datetime' (from dashboard config)
            field_type: 'date' or 'datetime' (field's type)

        Returns:
            Tuple: (normalized_start, normalized_end)
        """
        # Case 1: Dashboard uses date filter, field has datetime type
        if filter_type == "date" and field_type == "datetime":
            if isinstance(start, datetime):
                start = start.replace(hour=0, minute=0, second=0, microsecond=0)
            if isinstance(end, datetime):
                end = end.replace(hour=23, minute=59, second=59, microsecond=999999)

        # Case 2: Dashboard uses datetime filter, field has date type
        elif filter_type == "datetime" and field_type == "date":
            if isinstance(start, datetime):
                start = start.date()
            if isinstance(end, datetime):
                end = end.date()

        return start, end
