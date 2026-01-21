"""Common test utilities for mystic_reports_dashboard tests."""

from odoo.tests import TransactionCase


class DashboardTestCase(TransactionCase):
    """Base test class for dashboard tests with common setup."""

    @classmethod
    def setUpClass(cls):
        """Set up shared test data for all dashboard test classes."""
        super().setUpClass()
        cls.maxDiff = None

        # Model references
        cls.partner_model = cls.env["ir.model"]._get("res.partner")
        cls.user_model = cls.env["ir.model"]._get("res.users")

        # Partner field references
        cls.field_name = cls.env["ir.model.fields"]._get("res.partner", "name")
        cls.field_email = cls.env["ir.model.fields"]._get("res.partner", "email")
        cls.field_country = cls.env["ir.model.fields"]._get("res.partner", "country_id")
        cls.field_create_date = cls.env["ir.model.fields"]._get(
            "res.partner", "create_date"
        )

        # User field references
        cls.user_create_date = cls.env["ir.model.fields"]._get(
            "res.users", "create_date"
        )
