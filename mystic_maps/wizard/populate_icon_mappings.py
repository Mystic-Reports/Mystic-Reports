from odoo import api, fields, models


class PopulateIconMappingsWizard(models.TransientModel):
    _name = "mystic.map.populate.icon.wizard"
    _description = "Populate Icon Mappings"

    config_id = fields.Many2one(
        "mystic.map.config",
        string="Map Configuration",
        required=True,
    )
    category_model_id = fields.Many2one(
        "ir.model",
        string="Source Model",
        required=True,
        domain=[("transient", "=", False)],
        help="Model whose records will become icon mapping entries. "
        "Must have a 'name' field.",
    )

    @api.onchange("config_id")
    def _onchange_config_id(self):
        if self.config_id.category_model_id:
            self.category_model_id = self.config_id.category_model_id

    def action_populate(self):
        """Persist the chosen model on the config and populate."""
        self.ensure_one()
        self.config_id.category_model_id = self.category_model_id
        self.config_id.action_populate_icon_mappings()
        return {"type": "ir.actions.act_window_close"}
