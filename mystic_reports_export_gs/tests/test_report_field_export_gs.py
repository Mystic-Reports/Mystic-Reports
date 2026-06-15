from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestReportFieldExportGS(TransactionCase):
    def test_boolean_false_exports_as_false_text(self):
        model = self.env["ir.model"]._get("res.partner")
        create_date_field = self.env["ir.model.fields"].search(
            [("model_id", "=", model.id), ("name", "=", "create_date")],
            limit=1,
        )
        is_company_field = self.env["ir.model.fields"].search(
            [("model_id", "=", model.id), ("name", "=", "is_company")],
            limit=1,
        )
        partner = self.env["res.partner"].create(
            {
                "name": "Boolean Export Test",
                "is_company": False,
            }
        )
        export = self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Boolean Export",
                "model_id": model.id,
                "date_field_id": create_date_field.id,
                "period_type": "this_month",
                "field_line_ids": [
                    Command.create({"field_id": is_company_field.id}),
                ],
            }
        )

        data, __ = export._prepare_export_data()

        self.assertEqual(data[partner.id], ["FALSE"])

    def test_boolean_true_exports_as_true_text(self):
        model = self.env["ir.model"]._get("res.partner")
        create_date_field = self.env["ir.model.fields"].search(
            [("model_id", "=", model.id), ("name", "=", "create_date")],
            limit=1,
        )
        is_company_field = self.env["ir.model.fields"].search(
            [("model_id", "=", model.id), ("name", "=", "is_company")],
            limit=1,
        )
        partner = self.env["res.partner"].create(
            {
                "name": "Boolean Export Test Company",
                "is_company": True,
            }
        )
        export = self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Boolean Export",
                "model_id": model.id,
                "date_field_id": create_date_field.id,
                "period_type": "this_month",
                "field_line_ids": [
                    Command.create({"field_id": is_company_field.id}),
                ],
            }
        )

        data, __ = export._prepare_export_data()

        self.assertEqual(data[partner.id], ["TRUE"])
