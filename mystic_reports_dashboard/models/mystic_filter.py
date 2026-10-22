from collections import defaultdict

from odoo import Command, api, fields, models

WIDGET = "mystic.dashboard.widget"


class MysticFilter(models.Model):
    _inherit = "mystic.filter"

    widget_count = fields.Integer(string="Widgets", compute="_compute_usage")
    dashboard_count = fields.Integer(string="Dashboards", compute="_compute_usage")

    @api.model_create_multi
    def create(self, vals_list):
        """Create the filters; converting a widget's domain
        (``mystic_filter_convert_widget_id`` in the context), they hold it
        and take its place on the widget."""
        widget = self.env[WIDGET].browse(
            self.env.context.get("mystic_filter_convert_widget_id")
        )
        if widget:
            # Taken from the widget, not the form: the widget must show the
            # same records once its domain has moved
            vals_list = [
                {**vals, "model_id": widget.model_id.id, "domain": widget.domain}
                for vals in vals_list
            ]
        records = super().create(vals_list)
        if widget:
            widget.write(
                {
                    "filter_ids": [Command.link(record.id) for record in records],
                    "domain": "[]",
                }
            )
        return records

    def _compute_usage(self):
        usage = self._get_usage()
        for record in self:
            widget_ids, dashboard_ids = usage[record.id]
            record.widget_count = len(widget_ids)
            record.dashboard_count = len(dashboard_ids)

    def _get_usage(self):
        """The ids of the widgets naming each of these filters and of the
        dashboards showing them, as far as the user sees them."""
        widget_ids = {
            filter_.id: ids
            for filter_, ids in self.env[WIDGET]._read_group(
                [("filter_ids", "in", self.ids)], ["filter_ids"], ["id:array_agg"]
            )
        }
        items = self.env["mystic.dashboard.item"].search(
            [
                ("item_model", "=", WIDGET),
                ("item_id", "in", [i for ids in widget_ids.values() for i in ids]),
            ]
        )
        # Counted as the button lists them: archived dashboards and those out
        # of the user's sight left out
        visible = set(
            self.env["mystic.dashboard"]
            .search([("id", "in", items.dashboard_id.ids)])
            .ids
        )
        dashboards_of = defaultdict(set)
        for item in items:
            if item.dashboard_id.id in visible:
                dashboards_of[item.item_id].add(item.dashboard_id.id)
        usage = {}
        for record in self:
            ids = widget_ids.get(record._origin.id, [])
            usage[record.id] = (ids, set().union(*(dashboards_of[i] for i in ids)))
        return usage

    def action_view_widgets(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Widgets with %s", self.name),
            "res_model": WIDGET,
            "view_mode": "list,form",
            "domain": [("filter_ids", "in", self.ids)],
        }

    def action_view_dashboards(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Dashboards with %s", self.name),
            "res_model": "mystic.dashboard",
            "view_mode": "list,kanban,form",
            "domain": [("id", "in", list(self._get_usage()[self.id][1]))],
        }
