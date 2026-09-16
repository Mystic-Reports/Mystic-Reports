from datetime import timedelta

from odoo import fields
from odoo.fields import Command
from odoo.tests import Form, TransactionCase, tagged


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

    def test_many2one_sub_fields_expand_to_columns(self):
        model = self.env["ir.model"]._get("res.partner")
        ir_fields = self.env["ir.model.fields"]

        def field(name):
            return ir_fields.search(
                [("model_id", "=", model.id), ("name", "=", name)], limit=1
            )

        parent_field = field("parent_id")
        name_field = field("name")
        ref_field = field("ref")

        parent = self.env["res.partner"].create({"name": "Parent Co", "ref": "P-1"})
        child = self.env["res.partner"].create(
            {"name": "Child", "parent_id": parent.id}
        )
        orphan = self.env["res.partner"].create({"name": "Orphan"})

        export = self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Sub Field Export",
                "model_id": model.id,
                "date_field_id": field("create_date").id,
                "period_type": "this_month",
                "field_line_ids": [
                    Command.create(
                        {
                            "field_id": parent_field.id,
                            "sub_field_ids": [
                                Command.set((name_field + ref_field).ids)
                            ],
                        }
                    ),
                ],
            }
        )

        data, headers = export._prepare_export_data()

        # ir.model.fields is ordered by name, so "name" precedes "ref".
        self.assertEqual(
            list(headers),
            [
                f"{parent_field.field_description} / {name_field.field_description}",
                f"{parent_field.field_description} / {ref_field.field_description}",
            ],
        )
        self.assertEqual(data[child.id], ["Parent Co", "P-1"])
        self.assertEqual(data[orphan.id], ["", ""])

    def test_normalize_field_names_strips_special_characters(self):
        model = self.env["ir.model"]._get("res.partner")
        ir_fields = self.env["ir.model.fields"]

        def field(name):
            return ir_fields.search(
                [("model_id", "=", model.id), ("name", "=", name)], limit=1
            )

        parent_field = field("parent_id")
        name_field = field("name")
        parent_field.field_description = "Parent / Company"

        export = self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Normalize Export",
                "model_id": model.id,
                "date_field_id": field("create_date").id,
                "period_type": "this_month",
                "normalize_field_names": True,
                "field_line_ids": [
                    Command.create(
                        {
                            "field_id": parent_field.id,
                            "sub_field_ids": [Command.set(name_field.ids)],
                        }
                    ),
                ],
            }
        )

        __, headers = export._prepare_export_data()

        self.assertEqual(
            list(headers), [f"Parent Company {name_field.field_description}"]
        )

    def test_form_save_with_many2one_sub_fields(self):
        """Regression: picking related-model fields on a Many2one line and
        saving the form must not try to write base ir.model.fields props."""
        model = self.env["ir.model"]._get("res.partner")
        ir_fields = self.env["ir.model.fields"]

        def field(name):
            return ir_fields.search(
                [("model_id", "=", model.id), ("name", "=", name)], limit=1
            )

        parent_field = field("parent_id")
        name_field = field("name")

        with Form(self.env["mystic.report.field.export.gs"]) as form:
            form.name = "Form Save"
            form.model_id = model
            form.date_field_id = field("create_date")
            form.period_type = "this_month"
            with form.field_line_ids.new() as line:
                line.field_id = parent_field
                line.sub_field_ids.add(name_field)

        export = form.record
        self.assertEqual(export.field_line_ids.field_id, parent_field)
        self.assertEqual(export.field_line_ids.sub_field_ids, name_field)

    def test_line_metadata_mirrors_are_readonly(self):
        """field_ttype/field_relation must stay read-only so the web client
        never round-trips the writable delegated ir.model.fields columns."""
        line_fields = self.env["mystic.report.field.export.gs.field"]._fields
        self.assertTrue(line_fields["field_ttype"].readonly)
        self.assertTrue(line_fields["field_relation"].readonly)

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
