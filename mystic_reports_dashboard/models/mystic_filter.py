from collections import defaultdict

from odoo import Command, api, fields, models

from .mystic_filter_history import HISTORY_FIELDS

WIDGET = "mystic.dashboard.widget"


class MysticFilter(models.Model):
    _name = "mystic.filter"
    _inherit = ["mystic.filter", "mail.thread", "generic.tag.mixin"]
    # Whoever reads a filter may comment on it; only administrators edit it
    _mail_post_access = "read"

    history_ids = fields.One2many(
        "mystic.filter.history", "filter_id", string="Changes"
    )
    history_count = fields.Integer(string="History", compute="_compute_history_count")
    widget_count = fields.Integer(string="Widgets", compute="_compute_usage")
    dashboard_count = fields.Integer(string="Dashboards", compute="_compute_usage")

    @api.model_create_multi
    def create(self, vals_list):
        """With ``mystic_filter_convert_widget_id`` in the context, the
        widget's domain moves into the new filter."""
        widget = self.env[WIDGET].browse(
            self.env.context.get("mystic_filter_convert_widget_id")
        )
        if widget:
            # From the widget, not the form, so the widget shows the same records
            vals_list = [
                {**vals, "model_id": widget.model_id.id, "domain": widget.domain}
                for vals in vals_list
            ]
        records = super().create(vals_list)
        records._record_history()
        if widget:
            widget.write(
                {
                    "filter_ids": [Command.link(record.id) for record in records],
                    "domain": "[]",
                }
            )
        return records

    def write(self, vals):
        if not set(HISTORY_FIELDS) & vals.keys():
            return super().write(vals)
        before = {record: record._history_values() for record in self}
        result = super().write(vals)
        # Linked, not tracked: the chatter would show the domain as raw text
        for change in self._record_history(before):
            # Not inline: a call nested in another escapes term extraction
            link = change._get_html_link(self.env._("View"))
            change.filter_id._message_log(
                body=self.env._(
                    "Changed %(fields)s (%(link)s)", fields=change.summary, link=link
                )
            )
        return result

    def _history_values(self):
        self.ensure_one()
        return {
            "name": self.name,
            "model_id": self.model_id.id,
            "domain": self.domain,
        }

    def _record_history(self, before=None):
        """Record what changed on these filters since ``before``, their
        values by record; without it, their creation. Returns the history
        records."""
        vals_list = []
        for record in self:
            old = (before or {}).get(record, {})
            new = record._history_values()
            if old != new:
                vals_list.append(
                    {
                        "filter_id": record.id,
                        **{f"old_{name}": value for name, value in old.items()},
                        **{f"new_{name}": value for name, value in new.items()},
                    }
                )
        # Sudo: nobody edits the history; the user stays its creator
        return self.env["mystic.filter.history"].sudo().create(vals_list)

    @api.depends("history_ids")
    def _compute_history_count(self):
        for record in self:
            record.history_count = len(record.history_ids)

    def _compute_usage(self):
        usage = self._get_usage()
        for record in self:
            widget_ids, dashboard_ids = usage[record.id]
            record.widget_count = len(widget_ids)
            record.dashboard_count = len(dashboard_ids)

    def _get_usage(self):
        """Ids of the widgets using each filter and of their dashboards,
        among those the user can see."""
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
        # Same as the button lists: no archived or invisible dashboards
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

    def action_view_history(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("History of %s", self.name),
            "res_model": "mystic.filter.history",
            "view_mode": "list,form",
            "domain": [("filter_id", "=", self.id)],
        }
