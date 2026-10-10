"""A widget's own domain: what it may use, and what a broken one shows."""

from odoo.osv import expression
from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestWidgetDomain(DatavizTestCase):
    def _widget(self, domain):
        return self.env["mystic.dashboard.widget"].create(
            {
                "name": "Domain",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "domain": domain,
                "pivot_dimension_ids": [(0, 0, {"field_id": self.field_country.id})],
                "pivot_measure_ids": [(0, 0, {"aggregation": "count"})],
            }
        )

    def test_the_current_user_is_uid(self):
        widget = self._widget("[('create_uid', '=', uid)]")

        self.assertEqual(
            widget._build_custom_domain(), [("create_uid", "=", self.env.uid)]
        )

    def test_a_domain_that_cannot_be_evaluated_selects_nothing(self):
        """A stored filter that fails shows nothing, not every record."""
        widget = self._widget("[]")
        self.env.cr.execute(
            "UPDATE mystic_dashboard_widget SET domain = %s WHERE id = %s",
            ("[('id', '=', user.id)]", widget.id),
        )
        widget.invalidate_recordset(["domain"])

        logger = "odoo.addons.mystic_reports_utils.models.domain_builder_mixin"
        with self.assertLogs(logger, "ERROR"):
            self.assertEqual(widget._build_custom_domain(), expression.FALSE_DOMAIN)
            self.assertEqual(widget.get_widget_data()["rows"], [])
