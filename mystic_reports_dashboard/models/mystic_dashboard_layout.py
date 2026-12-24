# License OPL-1

from odoo import api, fields, models
from odoo.exceptions import ValidationError

# The grid every layout is expressed in: placements are stored in cells
LAYOUT_COLUMNS = 12
LAYOUT_ROW_HEIGHT = 44

# A print layout measures in millimetres, so a page holds a whole number of rows
PAPER_SIZES = {
    "a4": (210, 297),
    "a3": (297, 420),
    "a2": (420, 594),
    "letter": (216, 279),
}
PAGE_MARGIN_MM = 12
# The pitch a page's content is divided by; paper.scss then stretches the rows
# so that a page holds exactly this many of them
PRINT_ROW_HEIGHT_MM = 13


class MysticDashboardLayout(models.Model):
    """Where a dashboard's items sit on a grid.

    Layouts are optional: a dashboard without one flows its items by sequence
    and size instead.
    """

    _name = "mystic.dashboard.layout"
    _description = "Dashboard Layout"
    _order = "dashboard_id,kind,id"

    dashboard_id = fields.Many2one(
        "mystic.dashboard",
        required=True,
        ondelete="cascade",
        index=True,
    )
    kind = fields.Selection(
        [
            ("screen", "Screen"),
            ("print", "Print"),
        ],
        default="screen",
        required=True,
        index=True,
    )
    # The dashboard opens on its layout of the lowest sequence: see
    # mystic.dashboard._opening_layout
    sequence = fields.Integer(default=10)
    placement_ids = fields.One2many(
        "mystic.dashboard.layout.placement",
        "layout_id",
    )

    # Paper is only used by a print layout
    paper = fields.Selection(
        [
            ("a4", "A4"),
            ("a3", "A3"),
            ("a2", "A2"),
            ("letter", "Letter"),
        ],
        default="a4",
        required=True,
    )
    orientation = fields.Selection(
        [
            ("portrait", "Portrait"),
            ("landscape", "Landscape"),
        ],
        default="portrait",
        required=True,
    )
    rows_per_page = fields.Integer(
        compute="_compute_rows_per_page",
        help="Rows of the grid that fit on one page, margins taken out",
    )

    _sql_constraints = [
        (
            "dashboard_kind_uniq",
            "unique(dashboard_id, kind)",
            "A dashboard has at most one layout of each kind.",
        ),
    ]

    # Layouts are edited over RPC by whoever may edit the dashboard: the
    # access rules only say who may read it
    @api.model_create_multi
    def create(self, vals_list):
        layouts = super().create(vals_list)
        layouts.dashboard_id._check_editable("can_edit_layout")
        return layouts

    def write(self, vals):
        self.dashboard_id._check_editable("can_edit_layout")
        return super().write(vals)

    def unlink(self):
        self.dashboard_id._check_editable("can_edit_layout")
        return super().unlink()

    def _paper_size(self):
        """Width and height of the sheet in millimetres, as it is turned."""
        self.ensure_one()
        width, height = PAPER_SIZES[self.paper]
        if self.orientation == "landscape":
            width, height = height, width
        return width, height

    @api.depends("paper", "orientation")
    def _compute_rows_per_page(self):
        for layout in self:
            height = layout._paper_size()[1]
            layout.rows_per_page = (height - 2 * PAGE_MARGIN_MM) // PRINT_ROW_HEIGHT_MM

    def _copy_placements_from(self, source, items=None):
        """Start this layout from another one's placements, if it has any.

        :param items: dict mapping the source's items to this dashboard's,
            when the layouts belong to different dashboards; a placement of
            an item missing from it is left out
        """
        self.ensure_one()
        if items is None:
            items = {item: item for item in source.placement_ids.item_id}
        placements = source.placement_ids.filtered(lambda p: p.item_id in items)
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {**vals, "layout_id": self.id, "item_id": items[placement.item_id].id}
                for placement, vals in zip(
                    placements, placements.copy_data(), strict=True
                )
            ]
        )

    def _place_items_as_flow(self):
        """Start this layout from the dashboard's flow."""
        self.ensure_one()
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {"layout_id": self.id, **placement}
                for placement in self.dashboard_id._flow_placements()
            ]
        )

    def _page_setup(self):
        """Paper this layout prints on."""
        self.ensure_one()
        width, height = self._paper_size()
        return {
            "paper": self.paper,
            "orientation": self.orientation,
            "width_mm": width,
            "height_mm": height,
            "margin_mm": PAGE_MARGIN_MM,
            "rows_per_page": self.rows_per_page,
        }

    def _get_layout_data(self):
        """The layout as the dashboard view consumes it.

        :return: dict with the grid and its placements, keyed by dashboard item
        """
        self.ensure_one()
        return {
            "id": self.id,
            "kind": self.kind,
            "columns": LAYOUT_COLUMNS,
            "row_height": LAYOUT_ROW_HEIGHT,
            "page": self._page_setup() if self.kind == "print" else None,
            "placements": [
                {
                    "id": placement.id,
                    "item_id": placement.item_id.id,
                    "x": placement.x,
                    "y": placement.y,
                    "w": placement.w,
                    "h": placement.h,
                    "allow_page_break": placement.allow_page_break,
                    "page_break_before": placement.page_break_before,
                    "fit_content": placement.fit_content,
                }
                for placement in self.placement_ids
            ],
        }

    def save_placements(self, placements):
        """Write several placements of this layout at once.

        A drag can move every widget it pushes aside, so they are saved in one
        request.

        :param placements: list of dicts with ``id`` and any of ``x``, ``y``,
            ``w``, ``h``, ``allow_page_break``, ``page_break_before``,
            ``fit_content``
        """
        self.ensure_one()
        writable = (
            "x",
            "y",
            "w",
            "h",
            "allow_page_break",
            "page_break_before",
            "fit_content",
        )
        mine = {placement.id: placement for placement in self.placement_ids}
        for values in placements:
            placement = mine.get(values.get("id"))
            if placement:
                placement.write({key: values[key] for key in writable if key in values})
        return True

    def place_item(self, item_id, position=None):
        """Put an item on the grid and return the whole layout.

        :param position: optional dict with ``x``, ``y`` and optionally ``w``
            and ``h``; without it the item takes the first free spot
        """
        self.ensure_one()
        item = self.env["mystic.dashboard.item"].browse(item_id)
        position = position or {}
        # A width past the grid would never find a free spot
        w = max(
            1, min(position.get("w") or item._default_layout_width(), LAYOUT_COLUMNS)
        )
        h = max(1, position.get("h") or item._default_layout_height())
        if "x" in position:
            x = max(0, min(position["x"], LAYOUT_COLUMNS - w))
            y = max(0, position["y"])
        else:
            x, y = self._first_free_spot(w, h)

        values = {"x": x, "y": y, "w": w, "h": h}
        # An item already placed is moved: two drops can race, and the second
        # must not trip the one-per-item constraint
        placed = self.placement_ids.filtered(lambda p: p.item_id == item)
        if placed:
            placed.write(values)
        else:
            self.env["mystic.dashboard.layout.placement"].create(
                {"layout_id": self.id, "item_id": item.id, **values}
            )
        return self._get_layout_data()

    def place_all_items(self):
        """Put every item not yet on the grid in the first free spot, in order."""
        self.ensure_one()
        placed = self.placement_ids.item_id
        for item in self.dashboard_id.item_ids.sorted("sequence") - placed:
            self.place_item(item.id)
        return self._get_layout_data()

    def clear_placements(self):
        """Send every item back to the palette."""
        self.ensure_one()
        self.placement_ids.unlink()
        return self._get_layout_data()

    def _first_free_spot(self, w, h):
        """Scan the grid row by row for a spot of this size that is free."""
        taken = [(p.x, p.y, p.w, p.h) for p in self.placement_ids]
        y = 0
        while True:
            for x in range(0, LAYOUT_COLUMNS - w + 1):
                if not any(
                    x < tx + tw and tx < x + w and y < ty + th and ty < y + h
                    for tx, ty, tw, th in taken
                ):
                    return x, y
            y += 1


class MysticDashboardLayoutPlacement(models.Model):
    """Where one dashboard item sits in one layout."""

    _name = "mystic.dashboard.layout.placement"
    _description = "Dashboard Layout Placement"
    # Reading order, which the single-column fallback on a narrow screen keeps
    _order = "layout_id,y,x,id"

    layout_id = fields.Many2one(
        "mystic.dashboard.layout",
        required=True,
        ondelete="cascade",
        index=True,
    )
    item_id = fields.Many2one(
        "mystic.dashboard.item",
        required=True,
        ondelete="cascade",
        index=True,
    )
    x = fields.Integer(default=0, required=True)
    y = fields.Integer(default=0, required=True)
    w = fields.Integer(default=6, required=True)
    h = fields.Integer(default=4, required=True)

    # What this widget does where a printed page ends
    allow_page_break = fields.Boolean(
        default=True,
        help="A widget that may be split across pages; off keeps it whole, "
        "moving it to the next page when it no longer fits.",
    )
    page_break_before = fields.Boolean(
        help="Start this widget on a new page.",
    )
    # The grown height is measured on render, never stored: it depends on data
    fit_content = fields.Boolean(
        help="The box grows to show all its table or text rows, pushing the "
        "widgets below down. Its height is the minimum.",
    )

    _sql_constraints = [
        (
            "layout_item_uniq",
            "unique(layout_id, item_id)",
            "An item is placed at most once per layout.",
        ),
        (
            "positive_size",
            "CHECK (w > 0 AND h > 0)",
            "A placement covers at least one cell.",
        ),
        (
            "inside_grid",
            f"CHECK (x >= 0 AND y >= 0 AND x + w <= {LAYOUT_COLUMNS})",
            "A placement stays within the grid.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        placements = super().create(vals_list)
        placements.layout_id.dashboard_id._check_editable("can_edit_layout")
        return placements

    def write(self, vals):
        self.layout_id.dashboard_id._check_editable("can_edit_layout")
        return super().write(vals)

    def unlink(self):
        self.layout_id.dashboard_id._check_editable("can_edit_layout")
        return super().unlink()

    @api.constrains("layout_id", "item_id")
    def _check_item_belongs_to_dashboard(self):
        for placement in self:
            if placement.item_id.dashboard_id != placement.layout_id.dashboard_id:
                raise ValidationError(
                    self.env._("A layout can only place items of its own dashboard.")
                )
