"""Dashboard builder helper for programmatic dashboard creation."""


_STYLE_TAG = {
    "heading_1": "h1",
    "heading_2": "h2",
    "heading_3": "h3",
    "paragraph": "p",
    "small": "small",
}


class BubDashboardBuilder:
    """Helper that wraps repetitive widget+item creation for a single dashboard."""

    def __init__(self, env, dashboard, unit_id):
        self.env = env
        self.dashboard = dashboard
        self.unit_id = unit_id
        self._seq = 0
        self._model_cache = {}
        self._field_cache = {}

    # -------------------------------------------------------------------------
    # INTERNALS
    # -------------------------------------------------------------------------

    def _next_seq(self):
        self._seq += 10
        return self._seq

    def _unit_domain(self):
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
        if domain_extra:
            return f"[{unit_part}, {domain_extra}]"
        return f"[{unit_part}]"

    # -------------------------------------------------------------------------
    # PUBLIC API
    # -------------------------------------------------------------------------

    def add_text(self, title, style="heading_3"):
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
        return widget

    def add_page_break(self):
        widget = self.env["mystic.dashboard.static.widget"].create(
            {
                "name": "Page Break",
                "static_type": "page_break",
            }
        )
        self._link_item("mystic.dashboard.static.widget", widget, size="4")
        return widget

    def add_chart(
        self,
        name,
        model_name,
        domain_extra,
        x_field,
        y_field,
        y_agg="sum",
        chart_type="bar",
        series_field=None,
        date_field="date",
        size="4",
        override_period=None,
        show_stacked=False,
        x_axis_interval=None,
    ):
        model_rec = self._get_model(model_name)
        x_field_rec = self._get_field(model_name, x_field)
        y_field_rec = self._get_field(model_name, y_field) if y_field else False
        date_field_rec = (
            self._get_field(model_name, date_field) if date_field else False
        )

        vals = {
            "name": name,
            "model_id": model_rec.id,
            "widget_type": "chart",
            "chart_type": chart_type,
            "domain": self._build_domain(domain_extra),
            "x_axis_field_id": x_field_rec.id,
            "y_axis_aggregation": y_agg,
            "show_stacked": show_stacked,
        }

        if y_field_rec:
            vals["y_axis_measure_id"] = y_field_rec.id

        if date_field_rec:
            vals["date_field_id"] = date_field_rec.id

        if series_field:
            series_field_rec = self._get_field(model_name, series_field)
            vals["series_field_id"] = series_field_rec.id

        if x_axis_interval:
            vals["x_axis_interval"] = x_axis_interval

        if override_period:
            vals["override_dashboard_period"] = True
            vals["period_type"] = override_period

        widget = self.env["mystic.dashboard.widget"].create(vals)
        self._link_item("mystic.dashboard.widget", widget, size=size)
        return widget

    def add_pivot(
        self,
        name,
        model_name,
        domain_extra,
        row_field,
        measure_field,
        measure_agg="sum",
        col_field=None,
        date_field="date",
        size="4",
        extra_measures=None,
    ):
        model_rec = self._get_model(model_name)
        row_field_rec = self._get_field(model_name, row_field)
        measure_field_rec = (
            self._get_field(model_name, measure_field) if measure_field else False
        )
        date_field_rec = (
            self._get_field(model_name, date_field) if date_field else False
        )

        vals = {
            "name": name,
            "model_id": model_rec.id,
            "widget_type": "table",
            "table_mode": "pivot",
            "domain": self._build_domain(domain_extra),
            "pivot_dimension_ids": [
                (0, 0, {"field_id": row_field_rec.id, "sequence": 10})
            ],
        }

        if date_field_rec:
            vals["date_field_id"] = date_field_rec.id

        # Build measures list
        measures = []
        if measure_agg == "count":
            # Count aggregation must NOT have a field_id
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

        if col_field:
            col_field_rec = self._get_field(model_name, col_field)
            vals["pivot_col_field_id"] = col_field_rec.id

        widget = self.env["mystic.dashboard.widget"].create(vals)
        self._link_item("mystic.dashboard.widget", widget, size=size)
        return widget
