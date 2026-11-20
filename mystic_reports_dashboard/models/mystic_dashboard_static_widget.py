"""Dashboard static widget model for non-data elements (text/page breaks)."""

import logging

from odoo import api, fields, models

from .mystic_dashboard_layout import LAYOUT_COLUMNS

_logger = logging.getLogger(__name__)

TEXT_STYLE_DISPLAY = {
    "heading_1": "Heading 1",
    "heading_2": "Heading 2",
    "heading_3": "Heading 3",
    "paragraph": "Paragraph",
    "small": "Small Text",
}


class MysticDashboardStaticWidget(models.Model):
    """Dashboard static widget model for non-data dashboard elements.

    Unified model supporting multiple static widget types:
    - Text/HTML: Headings, paragraphs with customizable styling
    - Page Break: Pagination markers for print/PDF output

    This follows the same pattern as mystic.dashboard.widget which uses
    widget_type to distinguish between charts, tables, and pivots.

    Archived, a widget shows as a placeholder on its dashboard.
    """

    _name = "mystic.dashboard.static.widget"
    _inherit = ["mystic.dashboard.widget.mixin"]
    _description = "Dashboard Static Widget (Text/Page Break)"
    _order = "name,id"
    _dashboard_text_fields = ["text_content"]

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    name = fields.Char(help="Internal name for this widget")

    sequence = fields.Integer(
        default=10,
        index=True,
        help="Order in which the widget appears on the dashboard",
    )

    static_type = fields.Selection(
        [
            ("text", "Text/HTML"),
            ("page_break", "Page Break"),
        ],
        string="Static Widget Type",
        default="text",
        required=True,
        help="Type of static widget determines which fields are relevant",
    )

    # Text widget fields (only relevant when static_type='text')
    text_content = fields.Html(
        sanitize=True,
        help="The text/heading to display (supports HTML formatting)",
    )

    text_style = fields.Selection(
        [
            ("heading_1", "Heading 1 (Largest)"),
            ("heading_2", "Heading 2"),
            ("heading_3", "Heading 3"),
            ("paragraph", "Paragraph"),
            ("small", "Small Text"),
        ],
        default="heading_2",
        help="Visual style for the text",
    )

    text_align = fields.Selection(
        [
            ("left", "Left"),
            ("center", "Center"),
            ("right", "Right"),
        ],
        string="Text Alignment",
        default="left",
        help="Horizontal alignment of the text",
    )

    show_background = fields.Boolean(
        default=False,
        help="Display text with a padded background card style",
    )

    # -------------------------------------------------------------------------
    # CONSTRAINT METHODS
    # -------------------------------------------------------------------------

    @api.constrains("static_type", "text_content", "text_style")
    def _check_text_widget_requirements(self):
        """Validate that text widgets have required fields filled.

        :raises ValidationError: If text widget is missing content or style
        """
        for record in self:
            if record.static_type == "text":
                if not record.text_content:
                    raise models.ValidationError(
                        self.env._("Text content is required for text widgets")
                    )
                if not record.text_style:
                    raise models.ValidationError(
                        self.env._("Text style is required for text widgets")
                    )

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    @api.model
    def _dashboard_new_widget_action(self, dashboard):
        action = super()._dashboard_new_widget_action(dashboard)
        action["name"] = self.env._("Add Static Widget")
        action["context"].update(
            default_static_type="text", default_text_content="<p>Heading Text</p>"
        )
        return action

    def _dashboard_view_values(self):
        # Its content is all there is to draw
        return self.get_widget_data()

    def _dashboard_kind(self):
        # Drawn as its type
        return self.static_type

    def _dashboard_type_label(self):
        if self.static_type == "text":
            return TEXT_STYLE_DISPLAY.get(self.text_style, "Heading")
        if self.static_type == "page_break":
            return "Page Break"
        return super()._dashboard_type_label()

    def _dashboard_sketch_kind(self):
        return "text"

    def _dashboard_min_size(self):
        if self.static_type == "page_break":
            return (LAYOUT_COLUMNS, 1)
        return (2, 1)

    def _dashboard_default_height(self, size):
        return 1 if self.static_type == "page_break" else 2

    # -------------------------------------------------------------------------
    # HELPER METHODS
    # -------------------------------------------------------------------------

    def get_widget_data(self):
        """Return widget data for frontend rendering.

        Overrides parent to return placeholder data for archived widgets.
        Returns different structure based on static_type field.

        :return: Widget configuration and data
        :rtype: dict
        """
        self.ensure_one()

        # Return placeholder for archived widgets
        if not self.active:
            return {
                "id": self.id,
                "is_deleted": True,
                "widget_type": "deleted",
                "name": self.name,
            }

        if self.static_type == "text":
            return {
                "id": self.id,
                "widget_type": "text_line",
                "name": self.name,
                "text_content": self.text_content,
                "text_style": self.text_style,
                "text_align": self.text_align,
                "show_background": self.show_background,
            }
        elif self.static_type == "page_break":
            return {
                "id": self.id,
                "widget_type": "page_break",
                "name": self.name,
            }
        else:
            return {
                "id": self.id,
                "widget_type": "unknown",
                "name": self.name,
            }
