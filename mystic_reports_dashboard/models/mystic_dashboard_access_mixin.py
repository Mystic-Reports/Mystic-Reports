"""Access-control helper mixin deriving record visibility from dashboards.

Widgets and dashboard items are not owned by users directly: their visibility
must follow the dashboard(s) that reference them. This mixin exposes two
technical, non-stored computed booleans -- ``user_can_read`` and
``user_can_write`` -- whose *search* methods resolve, for the current user,
which records of the inheriting model are reachable through an accessible
dashboard.

Record rules consume these fields so that the (elaborate) ``mystic.dashboard``
visibility model is inherited by widgets/items **by reuse** rather than by
copying its domain into every child model -- the child rules therefore cannot
drift from the dashboard rules. ``mystic.dashboard.search([])`` already applies
the dashboard read rules, and ``can_edit`` already encodes the write rules, so
both sets are derived, not duplicated.
"""

from odoo import fields, models
from odoo.exceptions import UserError


class MysticDashboardAccessMixin(models.AbstractModel):
    _name = "mystic.dashboard.access.mixin"
    _description = "Dashboard-derived Access Control Helper"

    # When True, the current user can always reach records they created, even
    # if not (yet) linked to an accessible dashboard. Required for widgets
    # (the user-scoped "my widgets" library, and freshly created widgets not
    # yet wrapped in an item). MUST be False for the item itself, otherwise a
    # read-only viewer could inject an item into a dashboard they cannot edit.
    _access_include_own_records = True

    user_can_read = fields.Boolean(
        string="User Can Read",
        compute="_compute_user_can_access",
        search="_search_user_can_read",
        help="Technical field used by record rules: True when the current user "
        "may read this record through an accessible dashboard.",
    )
    user_can_write = fields.Boolean(
        string="User Can Write",
        compute="_compute_user_can_access",
        search="_search_user_can_write",
        help="Technical field used by record rules: True when the current user "
        "may write this record through an editable dashboard.",
    )

    # ------------------------------------------------------------------
    # COMPUTE (best-effort for UI; record rules rely on the search methods)
    # ------------------------------------------------------------------
    def _compute_user_can_access(self):
        readable = set(self._accessible_ids("read"))
        writable = set(self._accessible_ids("write"))
        for record in self:
            record.user_can_read = record.id in readable
            record.user_can_write = record.id in writable

    # ------------------------------------------------------------------
    # SEARCH (consumed by record rules)
    # ------------------------------------------------------------------
    def _search_user_can_read(self, operator, value):
        return self._search_user_can_access("read", operator, value)

    def _search_user_can_write(self, operator, value):
        return self._search_user_can_access("write", operator, value)

    def _search_user_can_access(self, mode, operator, value):
        if operator not in ("=", "!=") or not isinstance(value, bool):
            raise UserError(
                self.env._("Unsupported search on dashboard access field")
            )
        ids = self._accessible_ids(mode)
        # (= True) and (!= False) are positive; (= False) / (!= True) negate.
        positive = (operator == "=") == value
        return [("id", "in" if positive else "not in", ids)]

    # ------------------------------------------------------------------
    # RESOLUTION HELPERS
    # ------------------------------------------------------------------
    def _accessible_ids(self, mode):
        """Ids of records of this model the current user may access in ``mode``.

        A record is accessible when it belongs to a dashboard the user can read
        (``mode="read"``) or edit (``mode="write"``) -- and, for models with
        ``_access_include_own_records``, when the user created it.
        """
        # A record is readable when the user can read OR edit its dashboard,
        # and writable when the user can edit it. We reuse the dashboard's own
        # rules / can_edit rather than duplicating their domains (no drift).
        #
        # NOTE: this runs from within record-rule evaluation, where core calls
        # ``expression.expression(domain, self.sudo(), ...)`` -- so ``self`` is
        # in sudo mode, and the whole record-rule machinery disables itself
        # under su (both ``_apply_ir_rules`` and ``ir.rule._get_rules``
        # early-return). ``env.uid`` is still the real user though, so we rebind
        # to a non-su env to let the dashboard READ rules apply for them.
        #
        # ``can_edit`` (owner/editor/manager, excl. system) is the write set; it
        # is computed against env.user and is independent of the read rules, so
        # it also covers an owner of a 'shared' dashboard that the dashboard
        # read rule happens to omit. Every editable dashboard is necessarily in
        # ``readable | owned``, so filtering that candidate set is sufficient
        # (and bounded by the user's own dashboards).
        Dashboard = self.env["mystic.dashboard"]
        readable = Dashboard.with_env(self.env(su=False)).search([])
        owned = Dashboard.sudo().with_context(active_test=False).search(
            [("create_uid", "=", self.env.uid)]
        )
        candidate = Dashboard.sudo().browse(set(readable.ids) | set(owned.ids))
        if mode == "write":
            dashboards = candidate.filtered("can_edit")
        else:
            dashboards = candidate

        ids = set(self._ids_for_dashboards(dashboards))

        if self._access_include_own_records:
            own = (
                self.sudo()
                .with_context(active_test=False)
                .search([("create_uid", "=", self.env.uid)])
            )
            ids.update(own.ids)

        return list(ids)

    def _ids_for_dashboards(self, dashboards):
        """Map accessible dashboards to ids of records of this model.

        Default implementation resolves widgets through the polymorphic
        ``mystic.dashboard.item`` link (``item_model`` + ``item_id``). Models
        that own a real ``dashboard_id`` (the item) override this. ``sudo`` is
        used on the lookup tables only to avoid recursing back into the record
        rules being evaluated -- it does not widen the dashboards considered,
        which were already access-filtered above.
        """
        if not dashboards:
            return []
        items = (
            self.env["mystic.dashboard.item"]
            .sudo()
            .search(
                [
                    ("dashboard_id", "in", dashboards.ids),
                    ("item_model", "=", self._name),
                ]
            )
        )
        return items.mapped("item_id")
