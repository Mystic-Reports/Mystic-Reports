from odoo import api, fields, models

# The filter's fields a change is recorded for, each as old_* and new_*
HISTORY_FIELDS = ("name", "model_id", "domain")


class MysticFilterHistory(models.Model):
    """A change of a filter: its values before and after; its creator made it.
    The first record of a filter, its creation, has no values before."""

    _name = "mystic.filter.history"
    _description = "Mystic Filter History"
    _order = "id desc"

    filter_id = fields.Many2one(
        "mystic.filter", required=True, index=True, ondelete="cascade"
    )
    old_name = fields.Char()
    new_name = fields.Char()
    old_model_id = fields.Many2one("ir.model", ondelete="set null")
    new_model_id = fields.Many2one("ir.model", ondelete="set null")
    # For the domain editor, which needs the model of each domain
    old_model_name = fields.Char(related="old_model_id.model", string="Old Model Name")
    new_model_name = fields.Char(related="new_model_id.model", string="New Model Name")
    old_domain = fields.Text()
    new_domain = fields.Text()
    summary = fields.Char(string="Changes", compute="_compute_summary")

    @api.depends(
        *(f"{age}_{name}" for name in HISTORY_FIELDS for age in ("old", "new"))
    )
    def _compute_summary(self):
        labels = self.env["mystic.filter"].fields_get(HISTORY_FIELDS, ["string"])
        for record in self:
            # A filter's domain is never empty, so only a creation lacks one
            if not record.old_domain:
                record.summary = self.env._("Created")
                continue
            record.summary = ", ".join(
                labels[name]["string"]
                for name in HISTORY_FIELDS
                if record[f"old_{name}"] != record[f"new_{name}"]
            )

    @api.depends("summary")
    def _compute_display_name(self):
        for record in self:
            record.display_name = record.summary
