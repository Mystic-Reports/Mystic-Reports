from odoo import api, fields, models


class ExampleCounterWidget(models.Model):
    """A widget showing how many records of a model match its filters, in
    the period it is shown for: the least a kind of widget with data of its
    own can be."""

    _name = "example.counter.widget"
    _inherit = [
        # The records counted: a model, a domain, shared filters, and the
        # date field the period is applied to
        "mystic.domain.builder.mixin",
        # The name, the title and the note, the widget's place on a
        # dashboard, and what the dashboard view asks of it
        "mystic.dashboard.widget.mixin",
        # The dashboard's period, unless the widget is given its own
        "mystic.dashboard.period.mixin",
    ]
    _description = "Counter Widget (example)"
    # By which the client finds the component drawing it (counter_view.js)
    _dashboard_kind = "example_counter"
    # A quarter of the width, where a dashboard's items are listed
    _dashboard_item_size = "1"

    model_id = fields.Many2one(required=True)

    @api.onchange("model_id")
    def _clear_domain_filter(self):
        """The date field is the old model's too."""
        result = super()._clear_domain_filter()
        self.date_field_id = False
        return result

    # Private: asked from outside it would answer without what the
    # dashboard's own call checks first (`dashboard_data`)
    @api.private
    def get_widget_data(self):
        """What the view draws, for the dashboard period the context
        carries. The records are counted as the user."""
        self.ensure_one()
        return {"count": self.env[self.model_name].search_count(self._build_domain())}

    def _dashboard_drilldown_action(self, target):
        """The records behind the figure."""
        self.env[self.model_name].check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": self.name,
            "res_model": self.model_name,
            "domain": self._build_domain(),
            "views": [(False, "list")],
        }

    def _dashboard_placeholder_values(self, dashboard, now=None):
        """The period of its figure, which may be its own."""
        # Without a date field the period filters none of its records
        if not self.sudo().date_field_id:
            return dashboard._placeholder_values(None, "", now)
        return dashboard._placeholder_values(
            self._period_bounds(), self._period_name(self._period_config()), now
        )

    # How it is placed on a dashboard's grid, and drawn on a dashboard's card

    def _dashboard_sketch_kind(self):
        return "text"

    def _dashboard_min_size(self):
        return (1, 1)

    def _dashboard_default_width(self, size):
        return 2

    def _dashboard_default_height(self, size):
        return 1


class DashboardItem(models.Model):
    _inherit = "mystic.dashboard.item"

    # A dashboard holds a widget through an item: the model is one it may hold
    item_model = fields.Selection(
        selection_add=[("example.counter.widget", "Counter (example)")],
        ondelete={"example.counter.widget": "cascade"},
    )
