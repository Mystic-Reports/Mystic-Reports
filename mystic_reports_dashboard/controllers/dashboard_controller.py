import logging

from odoo import Command, http, models
from odoo.http import request

_logger = logging.getLogger(__name__)


class MysticDashboardController(http.Controller):
    def _build_dashboard_context(
        self,
        period=None,
        custom_start=None,
        custom_end=None,
        filter_type=None,
        period_id=None,
    ):
        """The context keys a widget reads the dashboard period from, out of
        the period the client sends."""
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
        return dashboard._view_data(layout_kind)

    @http.route("/mystic_dashboard/placeholders", type="json", auth="user")
    def placeholders(
        self,
        dashboard_id,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
        dashboard_period_id=None,
    ):
        """What the placeholders of a dashboard's text widgets and notes read
        for the dashboard period sent, as the widget routes take it."""
        dashboard = request.env["mystic.dashboard"].browse(dashboard_id).exists()
        if not dashboard:
            return {"error": "Dashboard not found"}
        dashboard.check_access("read")
        context = self._build_dashboard_context(
            dashboard_period,
            dashboard_custom_start,
            dashboard_custom_end,
            dashboard_filter_type,
            dashboard_period_id,
        )
        return dashboard.with_context(**context)._placeholders()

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

            vals = self._record_vals(Widget, widget_config)

            if not vals.get("model_id"):
                return {"error": "Model is required for preview"}

            # An in-memory record, with a table's rows clamped for the preview
            preview_widget = Widget.new(vals)
            preview_widget.max_records = min(preview_widget.max_records or 5, 5)
            data = preview_widget.get_widget_data()
            dashboard = self._preview_dashboard(widget_config.get("widget_id"))
            data["palette"] = preview_widget._chart_palette(dashboard._palette())
            data["placeholders"] = dashboard._widget_placeholder_values(
                preview_widget, Widget._dashboard_period_config()
            )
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

    @classmethod
    def _record_vals(cls, model, values):
        """Values for ``model`` from a form's values: the fields a user sets,
        many2ones by id (or ``[id, name]``), lines by their own values."""
        vals = {}
        for name, value in values.items():
            field = model._fields.get(name)
            if (
                not field
                or name in models.MAGIC_COLUMNS
                or field.related
                or (field.compute and not field.inverse)
            ):
                continue
            if field.type == "many2one":
                vals[name] = value[0] if isinstance(value, list) else value or False
            elif field.type == "one2many":
                comodel = model.env[field.comodel_name]
                vals[name] = [
                    Command.create(
                        {
                            key: line_value
                            for key, line_value in cls._record_vals(
                                comodel, line
                            ).items()
                            if key != field.inverse_name
                        }
                    )
                    for line in value or []
                ]
            elif field.type == "many2many":
                vals[name] = [Command.set(value or [])]
            else:
                vals[name] = value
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
        widget_id,
        source_id,
        x_value,
        x_label=None,
        dashboard_period=None,
        dashboard_custom_start=None,
        dashboard_custom_end=None,
        dashboard_filter_type=None,
        dashboard_period_id=None,
    ):
        """Get drill-down action for multi-widget data source.

        CRITICAL: Passes same context as widget_data to respect period filters.

        Args:
            widget_id: ID of the multi-widget
            source_id: ID of the data source within the multi-widget
            x_value: Key of the period: its first day, in ISO format
            x_label: Label of the period, for the title
            dashboard_period: Period type (same as widget_data)
            dashboard_custom_start: ISO datetime string for custom period start
            dashboard_custom_end: ISO datetime string for custom period end
            dashboard_filter_type: Filter type ('date' or 'datetime')
        """
        widget = request.env["mystic.dashboard.multi.widget"].browse(widget_id)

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
                source_id, x_value, x_label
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
