# License OPL-1

from odoo import api, fields, models
from odoo.exceptions import ValidationError

# The grid every layout is expressed in. Placements are stored in cells, so the
# numbers below are the only place that maps them to pixels.
LAYOUT_COLUMNS = 12
LAYOUT_ROW_HEIGHT = 44

# A print layout measures in millimetres instead: a page holds a whole number
# of rows, which is what makes page boundaries predictable.
PAPER_SIZES = {
    "a4": (210, 297),
    "a3": (297, 420),
    "letter": (216, 279),
}
PAGE_MARGIN_MM = 12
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
    placement_ids = fields.One2many(
        "mystic.dashboard.layout.placement",
        "layout_id",
    )

    # Paper only means something to a print layout; a screen one ignores it
    paper = fields.Selection(
        [
            ("a4", "A4"),
            ("a3", "A3"),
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

    @api.depends("paper", "orientation")
    def _compute_rows_per_page(self):
        for layout in self:
            width, height = PAPER_SIZES[layout.paper]
            if layout.orientation == "landscape":
                height = width
            usable = height - 2 * PAGE_MARGIN_MM
            layout.rows_per_page = int(usable // PRINT_ROW_HEIGHT_MM)

    def seed_from(self, source):
        """Fill an empty layout: from another layout, or from the dashboard.

        A print layout opens on the screen arrangement when there is one. A
        dashboard that has never been laid out has only an order of widgets,
        so they are stacked full width in that order.
        """
        self.ensure_one()
        if source:
            self._copy_placements_from(source)
        else:
            self._stack_items()

    def _stack_items(self):
        """Place every widget this layout can take, full width, in order."""
        self.ensure_one()
        items = self.dashboard_id.item_ids.sorted("sequence")
        if self.kind == "print":
            items = items.filtered(lambda item: item.print_support != "none")

        y = 0
        values = []
        for item in items:
            height = item.default_layout_height()
            values.append(
                {
                    "layout_id": self.id,
                    "item_id": item.id,
                    "x": 0,
                    "y": y,
                    "w": LAYOUT_COLUMNS,
                    "h": height,
                }
            )
            y += height
        self.env["mystic.dashboard.layout.placement"].create(values)

    def _copy_placements_from(self, source):
        """Start this layout from another one's placements.

        A print layout begins as the screen arrangement, which the user then
        rearranges for the page.
        """
        self.ensure_one()
        placements = source.placement_ids
        if self.kind == "print":
            placements = placements.filtered(
                lambda p: p.item_id.print_support != "none"
            )
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {
                    "layout_id": self.id,
                    "item_id": placement.item_id.id,
                    "x": placement.x,
                    "y": placement.y,
                    "w": placement.w,
                    "h": placement.h,
                }
                for placement in placements
            ]
        )

    def page_setup(self):
        """Paper this layout prints on, and the area it leaves for widgets."""
        self.ensure_one()
        width, height = PAPER_SIZES[self.paper]
        if self.orientation == "landscape":
            width, height = height, width
        return {
            "paper": self.paper,
            "orientation": self.orientation,
            "margin_mm": PAGE_MARGIN_MM,
            "row_height_mm": PRINT_ROW_HEIGHT_MM,
            "rows_per_page": self.rows_per_page,
            # What is left for widgets once the margins are taken out
            "printable_width_mm": width - 2 * PAGE_MARGIN_MM,
            "printable_height_mm": height - 2 * PAGE_MARGIN_MM,
        }

    def get_layout_data(self):
        """The layout as the dashboard view consumes it.

        :return: dict with the grid and its placements, keyed by dashboard item
        """
        self.ensure_one()
        return {
            "id": self.id,
            "kind": self.kind,
            "columns": LAYOUT_COLUMNS,
            "row_height": LAYOUT_ROW_HEIGHT,
            "page": self.page_setup() if self.kind == "print" else None,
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
                }
                for placement in self.placement_ids
            ],
        }

    def save_placements(self, placements):
        """Write the geometry of several placements of this layout at once.

        A drag settles the whole grid, not one widget, so they travel together
        rather than one request per widget pushed aside.

        :param placements: list of dicts with ``id`` and any of ``x``, ``y``,
            ``w``, ``h``, ``allow_page_break``, ``page_break_before``
        """
        self.ensure_one()
        writable = ("x", "y", "w", "h", "allow_page_break", "page_break_before")
        mine = {placement.id: placement for placement in self.placement_ids}
        for values in placements:
            placement = mine.get(values.get("id"))
            if placement:
                placement.write({key: values[key] for key in writable if key in values})
        return True

    def place_item(self, item_id, position=None):
        """Put an item on the grid and return the whole layout.

        A widget dropped on a spot lands there; released off the grid it takes
        the first free one. The layout comes back so the view does not have to
        guess where it went.

        :param position: optional dict with ``x``, ``y`` and, if the view knows
            them, ``w`` and ``h``
        """
        self.ensure_one()
        item = self.env["mystic.dashboard.item"].browse(item_id)
        position = position or {}
        w = position.get("w") or item.default_layout_width()
        h = position.get("h") or item.default_layout_height()
        if "x" in position:
            x = max(0, min(position["x"], LAYOUT_COLUMNS - w))
            y = max(0, position["y"])
        else:
            x, y = self._first_free_spot(w, h)

        values = {"x": x, "y": y, "w": w, "h": h}
        # Placing an item that is already placed moves it: two drops can race
        # one round trip, and the second must not trip the one-per-item rule
        placed = self.placement_ids.filtered(lambda p: p.item_id == item)
        if placed:
            placed.write(values)
        else:
            self.env["mystic.dashboard.layout.placement"].create(
                {"layout_id": self.id, "item_id": item.id, **values}
            )
        return self.get_layout_data()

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
    # Reading order: the fallback to a single column on a narrow screen keeps it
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

    # How this widget behaves where a printed page ends. The grid cannot know:
    # how tall a table prints depends on its rows and on how far its labels
    # wrap, so the reader says what matters -- a long table may run on, a short
    # one should stay whole.
    allow_page_break = fields.Boolean(
        default=True,
        help="A widget that may be split across pages; off keeps it whole, "
        "moving it to the next page when it no longer fits.",
    )
    page_break_before = fields.Boolean(
        help="Start this widget on a new page.",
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

    @api.constrains("layout_id", "item_id")
    def _check_item_belongs_to_dashboard(self):
        for placement in self:
            if placement.item_id.dashboard_id != placement.layout_id.dashboard_id:
                raise ValidationError(
                    self.env._("A layout can only place items of its own dashboard.")
                )

    @api.constrains("layout_id", "item_id")
    def _check_item_is_printable(self):
        for placement in self:
            if (
                placement.layout_id.kind == "print"
                and placement.item_id.print_support == "none"
            ):
                raise ValidationError(
                    self.env._(
                        "%s cannot be printed, so it cannot be placed on a print "
                        "layout.",
                        placement.item_id.item_name,
                    )
                )
