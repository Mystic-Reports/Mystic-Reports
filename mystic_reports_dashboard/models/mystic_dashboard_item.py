import logging

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class MysticDashboardItem(models.Model):
    """
    Polymorphic wrapper for dashboard widgets.

    This model uses Odoo's Reference field pattern to create a unified list
    that can contain both data widgets (charts/tables) and text widgets (headings).
    Similar to how mail.activity works with different document types.
    """

    _name = "mystic.dashboard.item"
    _description = "Dashboard Item (Polymorphic Widget Container)"
    _order = "dashboard_id,sequence,id"

    dashboard_id = fields.Many2one(
        "mystic.dashboard",
        string="Dashboard",
        required=True,
        ondelete="cascade",
        index=True,
    )

    sequence = fields.Integer(
        default=10,
        index=True,
        help="Order in which items appear on the dashboard",
    )

    active = fields.Boolean(
        default=True,
        index=True,
    )

    # Polymorphic reference fields (Odoo pattern)
    item_model = fields.Selection(
        [
            ("mystic.dashboard.widget", "Data Widget (Chart/Table)"),
            ("mystic.dashboard.static.widget", "Static Widget (Text/Page Break)"),
        ],
        string="Item Type",
        required=True,
        help="Type of widget this item references",
    )

    item_id = fields.Many2oneReference(
        string="Widget",
        model_field="item_model",
        required=True,
        ondelete="cascade",
        help="Reference to the actual widget record",
    )

    # Computed convenience fields
    item_ref = fields.Reference(
        string="Widget Reference",
        selection="_selection_item_models",
        compute="_compute_item_ref",
        store=False,
        help="Computed reference field for easy access",
    )

    item_name = fields.Char(
        string="Name",
        compute="_compute_item_details",
        store=False,
        help="Name from the referenced widget",
    )

    item_type_display = fields.Char(
        string="Type",
        compute="_compute_item_details",
        store=False,
        help="Display type (Chart, Table, Heading, etc.)",
    )

    # Layout configuration (moved from widgets)
    size = fields.Selection(
        [
            ("1", "25%"),
            ("2", "50%"),
            ("3", "75%"),
            ("4", "100%"),
        ],
        string="Width",
        default="2",
        required=True,
        help="Width of the widget in the dashboard grid",
    )

    @api.model
    def _selection_item_models(self):
        """Return available models for Reference field"""
        return [
            ("mystic.dashboard.widget", "Data Widget"),
            ("mystic.dashboard.static.widget", "Static Widget"),
        ]

    @api.depends("item_model", "item_id")
    def _compute_item_ref(self):
        """Compute reference field from model + id"""
        for item in self:
            if item.item_model and item.item_id:
                item.item_ref = f"{item.item_model},{item.item_id}"
            else:
                item.item_ref = False

    @api.depends("item_model", "item_id")
    def _compute_item_details(self):
        """Fetch details from referenced widget"""
        for item in self:
            if not item.item_model or not item.item_id:
                item.item_name = False
                item.item_type_display = False
                continue

            try:
                widget = self.env[item.item_model].browse(item.item_id)
                if not widget.exists():
                    item.item_name = _("Deleted Widget")
                    item.item_type_display = "N/A"
                    continue

                item.item_name = widget.name

                # Determine display type
                if item.item_model == "mystic.dashboard.static.widget":
                    if widget.static_type == "text":
                        style_map = {
                            "heading_1": "Heading 1",
                            "heading_2": "Heading 2",
                            "heading_3": "Heading 3",
                            "paragraph": "Paragraph",
                            "small": "Small Text",
                        }
                        item.item_type_display = style_map.get(
                            widget.text_style, "Heading"
                        )
                    elif widget.static_type == "page_break":
                        item.item_type_display = "Page Break"
                elif item.item_model == "mystic.dashboard.widget":
                    if widget.widget_type == "chart":
                        chart_map = {
                            "bar": "Bar Chart",
                            "line": "Line Chart",
                            "pie": "Pie Chart",
                        }
                        item.item_type_display = chart_map.get(
                            widget.chart_type, "Chart"
                        )
                    elif widget.widget_type == "table":
                        table_map = {
                            "simple": "Table",
                            "pivot": "Pivot Table",
                        }
                        item.item_type_display = table_map.get(
                            widget.table_mode, "Table"
                        )
                    else:
                        item.item_type_display = "Widget"
                else:
                    item.item_type_display = "Unknown"

            except Exception as e:
                _logger.warning(
                    "Failed to load widget details for item %s: %s", item.id, e
                )
                item.item_name = _("Error Loading Widget")
                item.item_type_display = "Error"

    # Note: Items are auto-created by widget create() hooks, no manual creation needed

    @api.constrains("item_model", "item_id")
    def _check_widget_exists(self):
        """Ensure referenced widget exists"""
        for item in self:
            if item.item_model and item.item_id:
                widget = self.env[item.item_model].browse(item.item_id)
                if not widget.exists():
                    raise ValidationError(
                        _("Referenced widget (ID: %s) does not exist in model %s")
                        % (item.item_id, item.item_model)
                    )

    def action_open_widget(self):
        """Open the referenced widget form"""
        self.ensure_one()
        if not self.item_model or not self.item_id:
            return

        return {
            "type": "ir.actions.act_window",
            "name": self.item_name or "Widget",
            "res_model": self.item_model,
            "res_id": self.item_id,
            "view_mode": "form",
            "target": "new",
        }
