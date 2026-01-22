"""Data fetching and formatting logic for multi-source widgets."""

import logging
from datetime import date, datetime, timedelta

from odoo import models
from odoo.tools.safe_eval import safe_eval

_logger = logging.getLogger(__name__)


class MysticDashboardMultiWidgetMixin(models.AbstractModel):
    """Mixin providing data fetching and Chart.js formatting for multi-source widgets."""

    _name = "mystic.dashboard.multi.widget.mixin"
    _description = "Multi-Widget Data Formatter Mixin"

    def copy_data(self, default=None):
        """Override copy_data to handle data sources for multi-widgets.

        Ensures all data source configurations are properly copied.

        :param dict default: Optional default values
        :return: List of value dicts for creating copies
        :rtype: list
        """
        if default is None:
            default = {}

        # Get base copy data from parent
        copy_data_list = super().copy_data(default)

        # Process each set of copy values
        for values in copy_data_list:
            # Copy data source configuration
            if hasattr(self, "data_source_ids") and "data_source_ids" not in values:
                values["data_source_ids"] = self._prepare_data_sources_copy()

        return copy_data_list

    def _prepare_data_sources_copy(self):
        """Prepare data source O2M values for copying.

        Includes all data source configuration: model, fields, aggregation,
        chart type, domain, and sequence.

        :return: List of (0, 0, values) tuples for O2M field
        :rtype: list
        """
        if not self.data_source_ids:
            return []

        return [
            (
                0,
                0,
                {
                    "sequence": source.sequence,
                    "label": source.label,
                    "model_id": source.model_id.id,
                    "date_field_id": source.date_field_id.id,
                    "measure_field_id": (
                        source.measure_field_id.id if source.measure_field_id else False
                    ),
                    "aggregation": source.aggregation,
                    "chart_type": source.chart_type,
                    "domain": source.domain,
                },
            )
            for source in self.data_source_ids
        ]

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
                        # Drill-down metadata
                        "source_id": source.id,
                        "raw_x_values": sorted_periods,  # Store raw period values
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

    # flake8: noqa: C901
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
                    # Extract the actual date from __range or __domain if available
                    # read_group adds these special keys when grouping by intervals
                    range_key = f"{groupby_key}_range"
                    domain_key = f"{groupby_key}_domain"

                    # Try to get the actual date value from range or domain
                    if range_key in group and isinstance(group[range_key], dict):
                        # Use the 'from' date from range
                        period_key = group[range_key].get("from")
                    elif domain_key in group and isinstance(group[domain_key], list):
                        # Extract from domain: [('field', '>=', date), ('field', '<=', date)]
                        for clause in group[domain_key]:
                            if isinstance(clause, (list, tuple)) and len(clause) == 3:
                                if clause[1] == ">=":
                                    period_key = clause[2]
                                    break
                        else:
                            period_key = self._normalize_period(period_value)
                    else:
                        # Fallback to normalizing the display value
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

        print('call _build_period_domain_for_source 1')
        print(f'call _build_period_domain_for_source source: {source}')
        print(f'call _build_period_domain_for_source dashboard_period_config: {dashboard_period_config}')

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

    def get_source_drilldown_action(self, source_id, x_value):
        """
        Build drill-down action for multi-widget data source.

        Args:
            source_id: ID of the data source
            x_value: Raw period value from read_group (date string or date object)

        Returns:
            dict: ir.actions.act_window to open list view
        """
        from odoo.osv import expression

        self.ensure_one()

        # Get the data source
        source = self.env["mystic.dashboard.multi.widget.data.source"].browse(source_id)
        if not source.exists():
            return {"error": "Data source not found"}

        # Build base domain from source configuration
        try:
            if source.domain and source.domain.strip():
                base_domain = safe_eval(source.domain)
            else:
                base_domain = []
        except Exception as e:
            _logger.warning("Invalid domain for source %s: %s", source.id, e)
            base_domain = []

        # Apply dashboard period filtering if configured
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
            base_domain = expression.AND([base_domain, period_domain])

        # Add cell-specific filter for the clicked period
        # Convert period value to date range based on interval
        date_field = source.date_field_id.name
        period_domain = self._build_period_range_domain(
            date_field, x_value, self.x_axis_interval, source.date_field_id.ttype
        )

        final_domain = expression.AND([base_domain, period_domain])

        return {
            "type": "ir.actions.act_window",
            "name": f"{source.label} - {x_value}",
            "res_model": source.model_name,
            "view_mode": "list,form",
            "views": [(False, "list"), (False, "form")],
            "domain": final_domain,
            "target": "current",
            "limit": 80,
            "context": {
                "create": False,
                "edit": False,
                "delete": False,
            },
        }

    def _build_period_range_domain(
        self, field_name, period_value, interval, field_type
    ):
        """
        Build date range domain from a period value.

        Args:
            field_name: Date field name
            period_value: Raw period value from read_group
            interval: Grouping interval (day, week, month, quarter, year)
            field_type: Field type ('date' or 'datetime')

        Returns:
            list: Domain clauses for the period range
        """

        # Parse period_value to a date
        if isinstance(period_value, (date, datetime)):
            period_date = (
                period_value if isinstance(period_value, date) else period_value.date()
            )
        elif isinstance(period_value, str):
            # Try parsing ISO format date string
            try:
                period_date = datetime.strptime(period_value, "%Y-%m-%d").date()
            except ValueError:
                _logger.warning(
                    "Cannot parse period value for drill-down: %s", period_value
                )
                return []
        else:
            _logger.warning("Invalid period value type: %s", type(period_value))
            return []

        # Calculate range based on interval
        if interval == "day":
            start_date = period_date
            end_date = period_date
        elif interval == "week":
            # Get week start (Monday)
            start_date = period_date - timedelta(days=period_date.weekday())
            end_date = start_date + timedelta(days=6)
        elif interval == "month":
            # First day of month
            start_date = period_date.replace(day=1)
            # Last day of month
            if start_date.month == 12:
                end_date = start_date.replace(
                    year=start_date.year + 1, month=1, day=1
                ) - timedelta(days=1)
            else:
                end_date = start_date.replace(
                    month=start_date.month + 1, day=1
                ) - timedelta(days=1)
        elif interval == "quarter":
            # First day of quarter
            quarter_month = ((period_date.month - 1) // 3) * 3 + 1
            start_date = period_date.replace(month=quarter_month, day=1)
            # Last day of quarter
            end_quarter_month = quarter_month + 2
            if end_quarter_month == 12:
                end_date = start_date.replace(
                    year=start_date.year + 1, month=1, day=1
                ) - timedelta(days=1)
            else:
                end_date = start_date.replace(
                    month=end_quarter_month + 1, day=1
                ) - timedelta(days=1)
        elif interval == "year":
            start_date = period_date.replace(month=1, day=1)
            end_date = period_date.replace(month=12, day=31)
        else:
            _logger.warning("Unknown interval: %s", interval)
            return []

        # Convert to datetime if field is datetime type
        if field_type == "datetime":
            start_dt = datetime.combine(start_date, datetime.min.time())
            end_dt = datetime.combine(end_date, datetime.max.time())
            return [
                (field_name, ">=", start_dt),
                (field_name, "<=", end_dt),
            ]
        else:
            return [
                (field_name, ">=", start_date),
                (field_name, "<=", end_date),
            ]
