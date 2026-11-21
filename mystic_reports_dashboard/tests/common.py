"""What the tests of a data widget's figures share."""

from odoo.tests import TransactionCase


class DatavizTestCase(TransactionCase):
    """A test of the data widget's charts, tables and pivots: the models
    and fields of partners and users they are made of."""

    @classmethod
    def setUpClass(cls):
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
        # Stored numeric field, valid as an aggregate measure
        cls.field_latitude = cls.env["ir.model.fields"]._get(
            "res.partner", "partner_latitude"
        )

        # User field references
        cls.user_create_date = cls.env["ir.model.fields"]._get(
            "res.users", "create_date"
        )
