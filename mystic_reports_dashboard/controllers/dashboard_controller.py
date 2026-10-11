import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

# What the dashboard view needs of a data widget, by model: its loader key
# and the fields it reads before fetching the data
WIDGET_FIELDS = {
    "mystic.dashboard.widget": (
        "data",
        [
            "name",
            "note",
            "widget_type",
            "chart_type",
            "show_legend",
            "legend_position",
            "show_grid",
            "show_stacked",
            "x_axis_label",
            "y_axis_label",
            "y_axis_decimals",
        ],
    ),
    "mystic.dashboard.multi.widget": (
        "multi",
        [
            "name",
            "note",
            "chart_type",
            "x_axis_interval",
            "show_legend",
            "legend_position",
            "show_grid",
            "x_axis_label",
            "y_axis_label",
        ],
    ),
}


class MysticDashboardController(http.Controller):
    def _build_dashboard_context(
        self,
        period=None,
        custom_start=None,
        custom_end=None,
        filter_type=None,
        period_id=None,
    ):
        """
        Build context dict from dashboard period parameters.

        Reusable helper to avoid duplication across widget_data, cell_drilldown,
        and chart_drilldown endpoints.
        """
        return request.env["mystic.dashboard"]._period_context(
            {
                "period": period,
                "period_id": period_id,
                "filter_type": filter_type,
                "custom_start": custom_start,
                "custom_end": custom_end,
            }
        )

    @http.route("/mystic_dashboard/load", type="json", auth="user")
    def load_dashboard(self, dashboard_id, layout_kind="screen"):
        """Load dashboard with widgets via dashboard items

        :param layout_kind: which layout to send, "screen" or "print"
        """
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id)

        if not dashboard.exists():
            return {"error": "Dashboard not found"}

        all_widgets = []
        palette = dashboard._palette()
        for item in dashboard.item_ids.sorted("sequence"):
            widget = item.item_ref
            if not widget:
                continue
            try:
                if item.item_model == "mystic.dashboard.static.widget":
                    widget_data = widget.get_widget_data()
                    widget_data["_widget_model"] = widget.static_type
                else:
                    key, names = WIDGET_FIELDS[item.item_model]
                    widget_data = widget.read(names)[0]
                    widget_data["_widget_model"] = key
                    widget_data["palette"] = widget._chart_palette(palette)
                widget_data.update(
                    item._layout_hints(), sequence=item.sequence, size=item.size
                )
                all_widgets.append(widget_data)
            except Exception as e:
                _logger.warning(
                    "Failed to load widget for item %s: %s", item.id, str(e)
                )

        layout = dashboard._get_layout(layout_kind)
        return {
            "dashboard": dashboard.read(["name", "sequence", "default_config"])[0],
            "widgets": all_widgets,
            # Until a layout is edited the dashboard shows its flow
            "layout": (
                layout._get_layout_data() if layout else dashboard._flow_layout_data()
            ),
            "can_edit": dashboard.can_edit,
            "can_edit_layout": dashboard.can_edit_layout,
        }

    @http.route("/mystic_dashboard/widget_data", type="json", auth="user")
    def widget_data(
        self,
        widget_id,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
        dashboard_period_id=None,
    ):
        """Fetch data for specific widget with optional dashboard period config.

        Args:
            widget_id: ID of the widget to fetch data for
            dashboard_period: Period type (today, yesterday, this_week, this_month, etc.)
            dashboard_custom_start: ISO datetime string for custom period start
            dashboard_custom_end: ISO datetime string for custom period end
            dashboard_filter_type: Filter type ('date' or 'datetime')
            dashboard_period_id: the predefined period, when dashboard_period
                is "mystic_period"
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
                dashboard_period_id,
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
        dashboard_period_id=None,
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
                dashboard_period_id,
            )

            return widget.with_context(**context).get_widget_data()
        except Exception as e:
            _logger.error("Failed to load multi-widget data", exc_info=True)
            return {"error": f"Failed to load multi-widget data: {str(e)}"}

    @http.route("/mystic_dashboard/widget_preview", type="json", auth="user")
    def widget_preview(self, widget_config, period=None):
        """Generate preview data from unsaved widget configuration

        :param period: a dashboard period to draw for, as the dashboard
            would pass it; None for the widget's own
        """
        try:
            Widget = request.env["mystic.dashboard.widget"].with_context(
                **request.env["mystic.dashboard"]._period_context({"period": period})
            )

            # Convert frontend config to create vals
            vals = self._prepare_preview_vals(widget_config)

            if not vals.get("model_id"):
                return {"error": "Model is required for preview"}

            # An in-memory record, with a table's rows clamped for the preview
            preview_widget = Widget.new(vals)
            preview_widget.max_records = min(preview_widget.max_records or 5, 5)
            data = preview_widget.get_widget_data()
            dashboard = self._preview_dashboard(widget_config.get("widget_id"))
            data["palette"] = preview_widget._chart_palette(dashboard._palette())
            return data

        except Exception as e:
            _logger.error("Failed to generate preview", exc_info=True)
            return {"error": f"Preview failed: {str(e)}"}

    @staticmethod
    def _preview_dashboard(widget_id):
        """The dashboard whose palette a saved widget's preview takes: the
        one the widget is on, when it is on exactly one."""
        dashboards = (
            request.env["mystic.dashboard.item"]
            .search(
                [
                    ("item_model", "=", "mystic.dashboard.widget"),
                    ("item_id", "=", widget_id or 0),
                ]
            )
            .dashboard_id
        )
        return dashboards if len(dashboards) == 1 else dashboards.browse()

    # flake8: noqa: C901
    def _prepare_preview_vals(self, config):
        """Convert frontend config dict to Odoo create vals"""
        vals = {}

        # Direct mappings for simple fields
        simple_fields = [
            "name",
            "note",
            "widget_type",
            "chart_type",
            "table_mode",
            "x_axis_interval",
            "series_interval",
            "y_axis_aggregation",
            "y_axis_decimals",
            "show_legend",
            "legend_position",
            "show_grid",
            "show_stacked",
            "show_stacked_100",
            "show_value_labels",
            "x_axis_label",
            "y_axis_label",
            "simple_sort_order",
            "max_records",
            "top_n",
            "top_n_others",
            "domain",
            "override_dashboard_period",
            "period_type",
            "fixed_start_date",
            "custom_start_date",
            "custom_end_date",
            "pivot_show_row_totals",
            "pivot_show_col_totals",
            "pivot_measure_headers",
            "table_header_orientation",
            "table_row_label_width",
            "pivot_col_date_granularity",
            "pivot_col_groups_policy",
            "pivot_col_others_label",
            "x_axis_groups_policy",
            "x_axis_others_label",
            "series_groups_policy",
            "series_others_label",
        ]

        for field in simple_fields:
            if field in config and config[field] is not None:
                vals[field] = config[field]

        # Many2one fields - handle [id, name] format or just id
        m2o_fields = [
            "model_id",
            "x_axis_field_id",
            "x_axis_display_field_id",
            "y_axis_measure_id",
            "series_field_id",
            "series_display_field_id",
            "simple_sort_field_id",
            "pivot_col_field_id",
            "pivot_col_display_field_id",
            "pivot_col_group_set_id",
            "x_axis_group_set_id",
            "series_group_set_id",
            "palette_id",
            "date_field_id",
            "mystic_period_id",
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

        # Table columns arrive as their lines' values, like the pivot's
        if "table_field_ids" in config:
            vals["table_field_ids"] = [
                (
                    0,
                    0,
                    {
                        "field_id": self._m2o_id(column.get("field_id")),
                        "sequence": column.get("sequence", 10),
                        "title": column.get("title"),
                    },
                )
                for column in config["table_field_ids"] or []
                if isinstance(column, dict)
            ]

        # Handle pivot dimensions and measures if present
        if "pivot_dimension_ids" in config:
            dims = config["pivot_dimension_ids"]
            if isinstance(dims, list) and dims:
                dim_commands = []
                for dim in dims:
                    if isinstance(dim, dict):
                        dim_vals = {
                            "field_id": self._m2o_id(dim.get("field_id")),
                            "sequence": dim.get("sequence", 10),
                            "title": dim.get("title"),
                            "groups_policy": dim.get("groups_policy") or "found",
                            "others_label": dim.get("others_label"),
                            "group_set_id": self._m2o_id(dim.get("group_set_id")),
                            "display_field_id": self._m2o_id(
                                dim.get("display_field_id")
                            ),
                            "date_granularity": dim.get("date_granularity") or False,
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
                            "field_id": self._m2o_id(measure.get("field_id")),
                            "aggregation": measure.get("aggregation", "sum"),
                            "condition": measure.get("condition") or False,
                            "sequence": measure.get("sequence", 10),
                            "show_values_as": measure.get("show_values_as", "absolute"),
                            "format_as_time": measure.get("format_as_time", False),
                            "decimals": measure.get("decimals") or False,
                            "blank_zero": measure.get("blank_zero", False),
                            "title": measure.get("title"),
                        }
                        measure_commands.append((0, 0, measure_vals))
                if measure_commands:
                    vals["pivot_measure_ids"] = measure_commands

        # Ensure name has a default
        if not vals.get("name"):
            vals["name"] = "Preview"

        return vals

    @staticmethod
    def _m2o_id(value):
        """The id of a many2one value as the client sends it: ``[id, name]``
        or the id itself."""
        return value[0] if isinstance(value, list) else value or False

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
        dashboard_period_id=None,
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
            dashboard_period_id: the predefined period, when dashboard_period
                is "mystic_period"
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
                return {"error": request.env._("Access denied")}
        except Exception:
            return {"error": "Invalid model configuration"}

        try:
            # Build same context as widget_data (respects period filters!)
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
                dashboard_period_id,
            )

            action = widget.with_context(**context).get_cell_drilldown_action(
                row_values, col_value, measure_idx
            )

            # Log the action for debugging
            _logger.info(
                "Drill-down action: model=%s, domain=%s, record_count=%s",
                action.get("res_model"),
                action.get("domain"),
                (
                    request.env[action["res_model"]].search_count(action["domain"])
                    if "domain" in action
                    else "N/A"
                ),
            )

            return action
        except Exception as e:
            _logger.error("Cell drill-down failed", exc_info=True)
            return {"error": f"Drill-down failed: {str(e)}"}

    @http.route("/mystic_dashboard/widget_dataset", type="json", auth="user")
    def widget_dataset(
        self,
        widget_id,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
        dashboard_period_id=None,
    ):
        """The action opening every record a widget is drawn from, for the
        dashboard period the widget is shown for."""
        widget = request.env["mystic.dashboard.widget"].browse(widget_id)
        if not widget.exists():
            return {"error": "Widget not found"}
        try:
            if not request.env[widget.model_name].check_access_rights(
                "read", raise_exception=False
            ):
                return {"error": request.env._("Access denied")}
        except Exception:
            return {"error": "Invalid model configuration"}
        try:
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
                dashboard_period_id,
            )
            return widget.with_context(**context).get_dataset_action()
        except Exception as e:
            _logger.error("Opening a widget's dataset failed", exc_info=True)
            return {"error": f"Opening the dataset failed: {str(e)}"}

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
        dashboard_period_id=None,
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
            dashboard_period_id: the predefined period, when dashboard_period
                is "mystic_period"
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
                return {"error": request.env._("Access denied")}
        except Exception:
            return {"error": "Invalid model configuration"}

        try:
            # Build same context as widget_data (respects period filters!)
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
                dashboard_period_id,
            )

            action = widget.with_context(**context).get_chart_drilldown_action(
                x_value, series_value
            )

            # Log the action for debugging
            _logger.info(
                "Chart drill-down action: model=%s, domain=%s, record_count=%s",
                action.get("res_model"),
                action.get("domain"),
                (
                    request.env[action["res_model"]].search_count(action["domain"])
                    if "domain" in action
                    else "N/A"
                ),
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
        dashboard_period_id=None,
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
                return {"error": request.env._("Access denied")}
        except Exception:
            return {"error": "Invalid source configuration"}

        try:
            # Build same context as widget_data (respects period filters!)
            context = self._build_dashboard_context(
                dashboard_period,
                dashboard_custom_start,
                dashboard_custom_end,
                dashboard_filter_type,
                dashboard_period_id,
            )

            action = widget.with_context(**context).get_source_drilldown_action(
                source_id, x_value
            )

            # Log the action for debugging
            _logger.info(
                "Multi-widget drill-down action: model=%s, domain=%s, record_count=%s",
                action.get("res_model"),
                action.get("domain"),
                (
                    request.env[action["res_model"]].search_count(action["domain"])
                    if "domain" in action
                    else "N/A"
                ),
            )

            return action
        except Exception as e:
            _logger.error("Multi-widget drill-down failed", exc_info=True)
            return {"error": f"Drill-down failed: {str(e)}"}
