import logging

from odoo import fields, http
from odoo.http import request

_logger = logging.getLogger(__name__)


class MysticDashboardController(http.Controller):
    def _build_dashboard_context(
        self, period=None, custom_start=None, custom_end=None, filter_type=None
    ):
        """
        Build context dict from dashboard period parameters.

        Reusable helper to avoid duplication across widget_data, cell_drilldown,
        and chart_drilldown endpoints.
        """
        context = {}
        if period:
            context["dashboard_period"] = period
            context["dashboard_filter_type"] = filter_type or "datetime"
            if custom_start:
                context["dashboard_custom_start"] = fields.Datetime.from_string(
                    custom_start
                )
            if custom_end:
                context["dashboard_custom_end"] = fields.Datetime.from_string(
                    custom_end
                )
        return context

    @http.route("/mystic_dashboard/load", type="json", auth="user")
    def load_dashboard(self, dashboard_id):
        """Load dashboard with widgets via dashboard items"""
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id)

        if not dashboard.exists():
            return {"error": "Dashboard not found"}

        # Load dashboard items (unified polymorphic list)
        items = dashboard.item_ids.sorted("sequence")
        all_widgets = []

        for item in items:
            try:
                # Resolve the polymorphic reference
                if item.item_model == "mystic.dashboard.widget":
                    widget = request.env["mystic.dashboard.widget"].browse(item.item_id)
                    if widget.exists():
                        widget_data = widget.read(
                            [
                                "name",
                                "widget_type",
                                "chart_type",
                                "sequence",
                                "show_legend",
                                "legend_position",
                                "show_grid",
                                "show_stacked",
                                "x_axis_label",
                                "y_axis_label",
                            ]
                        )[0]
                        widget_data["_widget_model"] = "data"
                        widget_data["sequence"] = item.sequence  # Use item sequence
                        widget_data["size"] = item.size  # Use item size
                        all_widgets.append(widget_data)

                elif item.item_model == "mystic.dashboard.multi.widget":
                    multi_widget = request.env["mystic.dashboard.multi.widget"].browse(
                        item.item_id
                    )
                    if multi_widget.exists():
                        widget_data = multi_widget.read(
                            [
                                "name",
                                "chart_type",
                                "x_axis_interval",
                                "show_legend",
                                "legend_position",
                                "show_grid",
                                "x_axis_label",
                                "y_axis_label",
                            ]
                        )[0]
                        widget_data["_widget_model"] = "multi"
                        widget_data["sequence"] = item.sequence
                        widget_data["size"] = item.size
                        all_widgets.append(widget_data)

                elif item.item_model == "mystic.dashboard.static.widget":
                    static_widget = request.env[
                        "mystic.dashboard.static.widget"
                    ].browse(item.item_id)
                    if static_widget.exists():
                        # Get widget data - method handles different static_type internally
                        widget_data = static_widget.get_widget_data()

                        # Determine _widget_model based on static_type
                        if static_widget.static_type == "text":
                            widget_data["_widget_model"] = "text"
                        elif static_widget.static_type == "page_break":
                            widget_data["_widget_model"] = "page_break"

                        widget_data["sequence"] = item.sequence  # Use item sequence
                        widget_data["size"] = item.size  # Use item size
                        all_widgets.append(widget_data)

                elif item.item_model == "mystic.dashboard.widget.map":
                    map_widget = request.env["mystic.dashboard.widget.map"].browse(
                        item.item_id
                    )
                    if map_widget.exists():
                        widget_data = map_widget.read(
                            [
                                "name",
                                "map_config_id",
                                "model_name",
                                "geo_field_name",
                                "coordinate_field_name",
                                "coordinate_format",
                                "target_type_field_name",
                            ]
                        )[0]
                        widget_data["_widget_model"] = "map"
                        widget_data["sequence"] = item.sequence
                        widget_data["size"] = item.size
                        all_widgets.append(widget_data)

            except Exception as e:
                _logger.warning(
                    "Failed to load widget for item %s: %s", item.id, str(e)
                )
                continue

        return {
            "dashboard": dashboard.read(["name", "sequence", "default_config"])[0],
            "widgets": all_widgets,
        }

    @http.route("/mystic_dashboard/widget_data", type="json", auth="user")
    def widget_data(
        self,
        widget_id,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
    ):
        """Fetch data for specific widget with optional dashboard period config.

        Args:
            widget_id: ID of the widget to fetch data for
            dashboard_period: Period type (today, yesterday, this_week, this_month, etc.)
            dashboard_custom_start: ISO datetime string for custom period start
            dashboard_custom_end: ISO datetime string for custom period end
            dashboard_filter_type: Filter type ('date' or 'datetime')
        """
        widget = request.env["mystic.dashboard.widget"].browse(widget_id)

        if not widget.exists():
            return {"error": "Widget not found"}

        try:
            # Build context with dashboard period configuration
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
            )

            return widget.with_context(**context).get_widget_data()
        except Exception as e:
            _logger.error("Failed to load widget data", exc_info=True)
            return {"error": f"Failed to load widget data: {str(e)}"}

    @http.route("/mystic_dashboard/multi_widget_data", type="json", auth="user")
    def multi_widget_data(
        self,
        widget_id,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
    ):
        """Fetch data for multi-source widget with optional dashboard period config.

        Args:
            widget_id: ID of the multi-widget to fetch data for
            dashboard_period: Period type (today, yesterday, this_week, etc.)
            dashboard_custom_start: ISO datetime string for custom period start
            dashboard_custom_end: ISO datetime string for custom period end
            dashboard_filter_type: Filter type ('date' or 'datetime')

        Returns:
            dict: Chart.js formatted data with aligned time-series
        """
        widget = request.env["mystic.dashboard.multi.widget"].browse(widget_id)

        if not widget.exists():
            return {"error": "Multi-widget not found"}

        try:
            # Build context with dashboard period configuration
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
            )

            return widget.with_context(**context).get_widget_data()
        except Exception as e:
            _logger.error("Failed to load multi-widget data", exc_info=True)
            return {"error": f"Failed to load multi-widget data: {str(e)}"}

    @http.route("/mystic_dashboard/map_widget_data", type="json", auth="user")
    def map_widget_data(
        self,
        widget_id,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
        viewport_bbox=None,
    ):
        """Fetch data for map widget with optional dashboard period config.

        Args:
            widget_id: ID of the map widget to fetch data for
            dashboard_period: Period type (today, yesterday, this_week, etc.)
            dashboard_custom_start: ISO datetime string for custom period start
            dashboard_custom_end: ISO datetime string for custom period end
            dashboard_filter_type: Filter type ('date' or 'datetime')
            viewport_bbox: [minLon, minLat, maxLon, maxLat] for spatial filtering

        Returns:
            dict: {mapConfig, markers, totalCount, useGeoField}
        """
        widget = request.env["mystic.dashboard.widget.map"].browse(widget_id)

        if not widget.exists():
            return {"error": "Map widget not found"}

        try:
            # Build context with dashboard period configuration
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
            )

            return widget.with_context(**context).get_widget_data(
                viewport_bbox=viewport_bbox
            )
        except Exception as e:
            _logger.error("Failed to load map widget data", exc_info=True)
            return {"error": f"Failed to load map widget data: {str(e)}"}

    @http.route("/mystic_dashboard/widget_preview", type="json", auth="user")
    def widget_preview(self, widget_config):
        """Generate preview data from unsaved widget configuration"""
        try:
            Widget = request.env["mystic.dashboard.widget"]

            # Convert frontend config to create vals
            vals = self._prepare_preview_vals(widget_config)

            if not vals.get("model_id"):
                return {"error": "Model is required for preview"}

            # Create a new record (in memory only via new())
            preview_widget = Widget.new(vals)

            # Generate preview data with limited records
            original_max = preview_widget.max_records
            preview_widget.max_records = min(original_max or 5, 5)

            try:
                return preview_widget.get_widget_data()
            finally:
                preview_widget.max_records = original_max

        except Exception as e:
            _logger.error("Failed to generate preview", exc_info=True)
            return {"error": f"Preview failed: {str(e)}"}

    # flake8: noqa: C901
    def _prepare_preview_vals(self, config):
        """Convert frontend config dict to Odoo create vals"""
        vals = {}

        # Direct mappings for simple fields
        simple_fields = [
            "name",
            "widget_type",
            "chart_type",
            "table_mode",
            "x_axis_interval",
            "y_axis_aggregation",
            "show_legend",
            "legend_position",
            "show_grid",
            "show_stacked",
            "x_axis_label",
            "y_axis_label",
            "simple_sort_order",
            "max_records",
            "pivot_show_row_totals",
            "pivot_show_col_totals",
        ]

        for field in simple_fields:
            if field in config and config[field] is not None:
                vals[field] = config[field]

        # Many2one fields - handle [id, name] format or just id
        m2o_fields = [
            "model_id",
            "x_axis_field_id",
            "y_axis_measure_id",
            "series_field_id",
            "simple_sort_field_id",
            "pivot_col_field_id",
            "pivot_col_display_field_id",
            "date_field_id",
        ]

        for field in m2o_fields:
            if field in config:
                value = config[field]
                if isinstance(value, list) and len(value) >= 1:
                    vals[field] = value[0]  # [id, name] format
                elif isinstance(value, int):
                    vals[field] = value
                elif value is False or value is None:
                    vals[field] = False

        # Many2many/One2many fields - table_field_ids
        if "table_field_ids" in config:
            field_ids = config["table_field_ids"]
            if isinstance(field_ids, list):
                # Extract IDs from various formats
                ids = []
                for item in field_ids:
                    if isinstance(item, int):
                        ids.append(item)
                    elif isinstance(item, list) and len(item) >= 1:
                        ids.append(item[0])
                if ids:
                    vals["table_field_ids"] = [(6, 0, ids)]

        # Handle pivot dimensions and measures if present
        if "pivot_dimension_ids" in config:
            dims = config["pivot_dimension_ids"]
            if isinstance(dims, list) and dims:
                dim_commands = []
                for dim in dims:
                    if isinstance(dim, dict):
                        dim_vals = {
                            "field_id": (
                                dim.get("field_id", [False])[0]
                                if isinstance(dim.get("field_id"), list)
                                else dim.get("field_id")
                            ),
                            "sequence": dim.get("sequence", 10),
                        }
                        dim_commands.append((0, 0, dim_vals))
                if dim_commands:
                    vals["pivot_dimension_ids"] = dim_commands

        if "pivot_measure_ids" in config:
            measures = config["pivot_measure_ids"]
            if isinstance(measures, list) and measures:
                measure_commands = []
                for measure in measures:
                    if isinstance(measure, dict):
                        measure_vals = {
                            "field_id": (
                                measure.get("field_id", [False])[0]
                                if isinstance(measure.get("field_id"), list)
                                else measure.get("field_id")
                            ),
                            "aggregation": measure.get("aggregation", "sum"),
                            "sequence": measure.get("sequence", 10),
                        }
                        measure_commands.append((0, 0, measure_vals))
                if measure_commands:
                    vals["pivot_measure_ids"] = measure_commands

        # Ensure name has a default
        if not vals.get("name"):
            vals["name"] = "Preview"

        return vals

    @http.route("/mystic_dashboard/cell_drilldown", type="json", auth="user")
    def cell_drilldown(
        self,
        widget_id,
        row_values,
        col_value=None,
        measure_idx=0,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
    ):
        """Get drill-down action for pivot table cell.

        CRITICAL: Passes same context as widget_data to respect period filters.

        Args:
            widget_id: ID of the widget
            row_values: List of raw dimension values for the row
            col_value: Raw column dimension value (optional)
            measure_idx: Measure index (for future multi-measure support)
            dashboard_period: Period type (same as widget_data)
            dashboard_custom_start: ISO datetime string for custom period start
            dashboard_custom_end: ISO datetime string for custom period end
            dashboard_filter_type: Filter type ('date' or 'datetime')
        """
        widget = request.env["mystic.dashboard.widget"].browse(widget_id)

        if not widget.exists():
            return {"error": "Widget not found"}

        # Check read access on target model
        try:
            model_name = widget.model_name
            if not request.env[model_name].check_access_rights(
                "read", raise_exception=False
            ):
                from odoo import _

                return {"error": _("Access denied")}
        except Exception:
            return {"error": "Invalid model configuration"}

        try:
            # Build same context as widget_data (respects period filters!)
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
            )

            action = widget.with_context(**context).get_cell_drilldown_action(
                row_values, col_value, measure_idx
            )

            # Log the action for debugging
            _logger.info(
                "Drill-down action: model=%s, domain=%s, record_count=%s",
                action.get("res_model"),
                action.get("domain"),
                request.env[action["res_model"]].search_count(action["domain"])
                if "domain" in action
                else "N/A",
            )

            return action
        except Exception as e:
            _logger.error("Cell drill-down failed", exc_info=True)
            return {"error": f"Drill-down failed: {str(e)}"}

    @http.route("/mystic_dashboard/chart_drilldown", type="json", auth="user")
    def chart_drilldown(
        self,
        widget_id,
        x_value,
        series_value=None,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
    ):
        """Get drill-down action for chart data point.

        CRITICAL: Passes same context as widget_data to respect period filters.

        Args:
            widget_id: ID of the widget
            x_value: Value from X-axis field (date, category, etc.)
            series_value: Value from series field (optional)
            dashboard_period: Period type (same as widget_data)
            dashboard_custom_start: ISO datetime string for custom period start
            dashboard_custom_end: ISO datetime string for custom period end
            dashboard_filter_type: Filter type ('date' or 'datetime')
        """
        widget = request.env["mystic.dashboard.widget"].browse(widget_id)

        if not widget.exists():
            return {"error": "Widget not found"}

        # Check read access on target model
        try:
            model_name = widget.model_name
            if not request.env[model_name].check_access_rights(
                "read", raise_exception=False
            ):
                from odoo import _

                return {"error": _("Access denied")}
        except Exception:
            return {"error": "Invalid model configuration"}

        try:
            # Build same context as widget_data (respects period filters!)
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
            )

            action = widget.with_context(**context).get_chart_drilldown_action(
                x_value, series_value
            )

            # Log the action for debugging
            _logger.info(
                "Chart drill-down action: model=%s, domain=%s, record_count=%s",
                action.get("res_model"),
                action.get("domain"),
                request.env[action["res_model"]].search_count(action["domain"])
                if "domain" in action
                else "N/A",
            )

            return action
        except Exception as e:
            _logger.error("Chart drill-down failed", exc_info=True)
            return {"error": f"Drill-down failed: {str(e)}"}

    @http.route("/mystic_dashboard/multi_source_drilldown", type="json", auth="user")
    def multi_source_drilldown(
        self,
        multi_widget_id,
        source_id,
        x_value,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
    ):
        """Get drill-down action for multi-widget data source.

        CRITICAL: Passes same context as widget_data to respect period filters.

        Args:
            multi_widget_id: ID of the multi-widget
            source_id: ID of the data source within the multi-widget
            x_value: Value from X-axis (period string)
            dashboard_period: Period type (same as widget_data)
            dashboard_custom_start: ISO datetime string for custom period start
            dashboard_custom_end: ISO datetime string for custom period end
            dashboard_filter_type: Filter type ('date' or 'datetime')
        """
        widget = request.env["mystic.dashboard.multi.widget"].browse(multi_widget_id)

        if not widget.exists():
            return {"error": "Multi-widget not found"}

        # Check read access on target model
        try:
            source = request.env["mystic.dashboard.multi.widget.data.source"].browse(
                source_id
            )
            if not source.exists():
                return {"error": "Data source not found"}

            model_name = source.model_name
            if not request.env[model_name].check_access_rights(
                "read", raise_exception=False
            ):
                from odoo import _

                return {"error": _("Access denied")}
        except Exception:
            return {"error": "Invalid source configuration"}

        try:
            # Build same context as widget_data (respects period filters!)
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
            )

            action = widget.with_context(**context).get_source_drilldown_action(
                source_id, x_value
            )

            # Log the action for debugging
            _logger.info(
                "Multi-widget drill-down action: model=%s, domain=%s, record_count=%s",
                action.get("res_model"),
                action.get("domain"),
                request.env[action["res_model"]].search_count(action["domain"])
                if "domain" in action
                else "N/A",
            )

            return action
        except Exception as e:
            _logger.error("Multi-widget drill-down failed", exc_info=True)
            return {"error": f"Drill-down failed: {str(e)}"}
