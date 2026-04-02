"""Dashboard implementation of the ComponentRenderer protocol."""

_STYLE_TAG = {
    "heading_1": "h1",
    "heading_2": "h2",
    "heading_3": "h3",
    "paragraph": "p",
    "small": "small",
}


def _convert_to_dashboard_type(chart_type):
    """Doughnut is not supported by mystic dashboard — use pie instead."""
    if chart_type == "doughnut":
        return "pie"
    return chart_type


class DashboardComponentRenderer:
    """Render section dicts to mystic.dashboard widget records."""

    _handlers = {
        "pivot": "_render_pivot",
        "chart": "_render_chart",
        "text": "_render_text",
        "page_break": "_render_page_break",
    }

    def __init__(self, env, dashboard, unit_id, context=None):
        self.env = env
        self.dashboard = dashboard
        self.unit_id = unit_id
        self.context = context or {}
        self._seq = 0
        self._model_cache = {}
        self._field_cache = {}

    # -- dispatch override: handlers are method names, not functions ----------

    def render(self, sections):
        for section in sections:
            handler_name = self._handlers.get(section["type"])
            if handler_name:
                getattr(self, handler_name)(section)

    # -- internals (moved from BubDashboardBuilder) ---------------------------

    def _next_seq(self):
        self._seq += 10
        return self._seq

    def _unit_domain(self):
        if not self.unit_id:
            return None
        return f"('unit_id', 'child_of', {self.unit_id})"

    def _get_model(self, model_name):
        if model_name not in self._model_cache:
            self._model_cache[model_name] = self.env["ir.model"].search(
                [("model", "=", model_name)], limit=1
            )
        return self._model_cache[model_name]

    def _get_field(self, model_name, field_name):
        key = (model_name, field_name)
        if key not in self._field_cache:
            model_rec = self._get_model(model_name)
            self._field_cache[key] = self.env["ir.model.fields"].search(
                [("model_id", "=", model_rec.id), ("name", "=", field_name)],
                limit=1,
            )
        return self._field_cache[key]

    def _link_item(self, item_model, widget, size="4"):
        self.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": self.dashboard.id,
                "item_model": item_model,
                "item_id": widget.id,
                "sequence": self._next_seq(),
                "size": size,
            }
        )

    def _build_domain(self, domain_extra):
        unit_part = self._unit_domain()
        parts = [p for p in (unit_part, domain_extra) if p]
        if parts:
            return f"[{', '.join(parts)}]"
        return "[]"

    def _domain_to_str(self, domain_list):
        if not domain_list:
            return None
        parts = []
        for item in domain_list:
            parts.append(repr(item))
        return ", ".join(parts)

    # -- section handlers -----------------------------------------------------

    def _render_text(self, section):
        title = section["title"]
        if section.get("dynamic_title") and self.context:
            title = title.format(**self.context)
        style = section.get("style", "heading_3")
        tag = _STYLE_TAG.get(style, "h3")
        widget = self.env["mystic.dashboard.static.widget"].create(
            {
                "name": title,
                "static_type": "text",
                "text_style": style,
                "text_content": f"<{tag}>{title}</{tag}>",
            }
        )
        self._link_item("mystic.dashboard.static.widget", widget, size="4")

    def _render_page_break(self, _section):
        widget = self.env["mystic.dashboard.static.widget"].create(
            {
                "name": "Page Break",
                "static_type": "page_break",
            }
        )
        self._link_item("mystic.dashboard.static.widget", widget, size="4")

    def _render_chart(self, section):
        model_name = section["model"]
        model_rec = self._get_model(model_name)
        x_field_rec = self._get_field(model_name, section["x"])
        y_field = section.get("y")
        y_field_rec = self._get_field(model_name, y_field) if y_field else False
        date_field = section.get("date_field", "date")
        date_field_rec = (
            self._get_field(model_name, date_field) if date_field else False
        )

        vals = {
            "name": section["title"],
            "model_id": model_rec.id,
            "widget_type": "chart",
            "chart_type": _convert_to_dashboard_type(section.get("chart_type", "bar")),
            "domain": self._build_domain(
                self._domain_to_str(section.get("domain_extra"))
            ),
            "x_axis_field_id": x_field_rec.id,
            "y_axis_aggregation": section.get("y_agg", "sum"),
            "show_stacked": section.get("stacked", False),
        }

        if y_field_rec:
            vals["y_axis_measure_id"] = y_field_rec.id
        if date_field_rec:
            vals["date_field_id"] = date_field_rec.id

        series_field = section.get("series")
        if series_field:
            vals["series_field_id"] = self._get_field(model_name, series_field).id

        x_interval = section.get("x_interval")
        if x_interval:
            vals["x_axis_interval"] = x_interval

        override_period = section.get("override_period")
        if override_period:
            vals["override_dashboard_period"] = True
            vals["period_type"] = override_period

        widget = self.env["mystic.dashboard.widget"].create(vals)
        self._link_item(
            "mystic.dashboard.widget", widget, size=section.get("size", "4")
        )

    def _render_pivot(self, section):
        model_name = section["model"]
        model_rec = self._get_model(model_name)
        row_field_rec = self._get_field(model_name, section["row"])
        measure_field = section.get("measure")
        measure_field_rec = (
            self._get_field(model_name, measure_field) if measure_field else False
        )
        date_field = section.get("date_field", "date")
        date_field_rec = (
            self._get_field(model_name, date_field) if date_field else False
        )
        measure_agg = section.get("agg", "sum")

        vals = {
            "name": section["title"],
            "model_id": model_rec.id,
            "widget_type": "table",
            "table_mode": "pivot",
            "domain": self._build_domain(
                self._domain_to_str(section.get("domain_extra"))
            ),
            "pivot_dimension_ids": [
                (0, 0, {"field_id": row_field_rec.id, "sequence": 10})
            ],
        }

        if date_field_rec:
            vals["date_field_id"] = date_field_rec.id

        measures = []
        if measure_agg == "count":
            measures.append((0, 0, {"aggregation": "count", "sequence": 10}))
        elif measure_field_rec:
            measures.append(
                (
                    0,
                    0,
                    {
                        "field_id": measure_field_rec.id,
                        "aggregation": measure_agg,
                        "sequence": 10,
                    },
                )
            )
        extra_measures = section.get("extra_measures")
        if extra_measures:
            for seq_offset, (ex_field, ex_agg) in enumerate(extra_measures, start=2):
                if ex_agg == "count":
                    measures.append(
                        (0, 0, {"aggregation": "count", "sequence": seq_offset * 10})
                    )
                else:
                    ex_field_rec = self._get_field(model_name, ex_field)
                    measures.append(
                        (
                            0,
                            0,
                            {
                                "field_id": ex_field_rec.id,
                                "aggregation": ex_agg,
                                "sequence": seq_offset * 10,
                            },
                        )
                    )
        if measures:
            vals["pivot_measure_ids"] = measures

        col_field = section.get("col")
        if col_field:
            vals["pivot_col_field_id"] = self._get_field(model_name, col_field).id

        widget = self.env["mystic.dashboard.widget"].create(vals)
        self._link_item("mystic.dashboard.widget", widget, size="4")
