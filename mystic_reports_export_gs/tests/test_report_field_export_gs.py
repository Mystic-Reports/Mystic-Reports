from datetime import timedelta

from odoo import fields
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

    def test_matching_record_count_uses_period_and_domain(self):
        model = self.env["ir.model"]._get("res.partner")
        create_date_field = self.env["ir.model.fields"].search(
            [("model_id", "=", model.id), ("name", "=", "create_date")],
            limit=1,
        )
        self.env["res.partner"].create(
            [
                {"name": "Matching Count Test A"},
                {"name": "Matching Count Test B"},
                {"name": "Not Matching Count Test"},
            ]
        )
        now = fields.Datetime.now()
        export = self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Matching Count Export",
                "model_id": model.id,
                "date_field_id": create_date_field.id,
                "period_type": "custom",
                "custom_start_date": now - timedelta(minutes=1),
                "custom_end_date": now + timedelta(minutes=1),
                "domain": (
                    "[('name', 'in', "
                    "['Matching Count Test A', 'Matching Count Test B'])]"
                ),
            }
        )

        self.assertEqual(export.matching_record_count, 2)

        action = export.action_open_matching_records()

        self.assertEqual(action["type"], "ir.actions.act_window")
        self.assertEqual(action["res_model"], "res.partner")
        self.assertEqual(action["view_mode"], "list,form")
        self.assertEqual(
            set(self.env["res.partner"].search(action["domain"]).mapped("name")),
            {"Matching Count Test A", "Matching Count Test B"},
        )
