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

    def test_alias_overrides_plain_field_header(self):
        model = self.env["ir.model"]._get("res.partner")
        ir_fields = self.env["ir.model.fields"]

        def field(name):
            return ir_fields.search(
                [("model_id", "=", model.id), ("name", "=", name)], limit=1
            )

        export = self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Alias Export",
                "model_id": model.id,
                "date_field_id": field("create_date").id,
                "period_type": "this_month",
                "field_line_ids": [
                    Command.create(
                        {"field_id": field("name").id, "alias": "Partner Name"}
                    ),
                ],
            }
        )

        __, headers = export._prepare_export_data()

        self.assertEqual(list(headers), ["Partner Name"])

    def test_alias_overrides_single_sub_field_header(self):
        model = self.env["ir.model"]._get("res.partner")
        ir_fields = self.env["ir.model.fields"]

        def field(name):
            return ir_fields.search(
                [("model_id", "=", model.id), ("name", "=", name)], limit=1
            )

        export = self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Alias Sub Field Export",
                "model_id": model.id,
                "date_field_id": field("create_date").id,
                "period_type": "this_month",
                "field_line_ids": [
                    Command.create(
                        {
                            "field_id": field("parent_id").id,
                            "sub_field_ids": [Command.set(field("name").ids)],
                            "alias": "Company",
                        }
                    ),
                ],
            }
        )

        __, headers = export._prepare_export_data()

        self.assertEqual(list(headers), ["Company"])

    def test_alias_ignored_with_multiple_sub_fields(self):
        """Backend fallback: even if an alias reaches storage alongside
        several sub-fields (e.g. a direct write bypassing the onchange),
        export must still fall back to the concatenated headers."""
        model = self.env["ir.model"]._get("res.partner")
        ir_fields = self.env["ir.model.fields"]

        def field(name):
            return ir_fields.search(
                [("model_id", "=", model.id), ("name", "=", name)], limit=1
            )

        parent_field = field("parent_id")
        name_field = field("name")
        ref_field = field("ref")

        export = self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Alias Ignored Export",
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
                            "alias": "Company",
                        }
                    ),
                ],
            }
        )

        __, headers = export._prepare_export_data()

        self.assertEqual(
            list(headers),
            [
                f"{parent_field.field_description} / {name_field.field_description}",
                f"{parent_field.field_description} / {ref_field.field_description}",
            ],
        )

    def test_onchange_clears_alias_with_multiple_sub_fields(self):
        model = self.env["ir.model"]._get("res.partner")
        ir_fields = self.env["ir.model.fields"]

        def field(name):
            return ir_fields.search(
                [("model_id", "=", model.id), ("name", "=", name)], limit=1
            )

        with Form(self.env["mystic.report.field.export.gs"]) as form:
            form.name = "Onchange Alias Clear"
            form.model_id = model
            form.date_field_id = field("create_date")
            form.period_type = "this_month"
            with form.field_line_ids.new() as line:
                line.field_id = field("parent_id")
                line.sub_field_ids.add(field("name"))
                line.alias = "Company"
                line.sub_field_ids.add(field("ref"))

        export = form.record
        self.assertFalse(export.field_line_ids.alias)

    def test_alias_readonly_with_multiple_sub_fields(self):
        """The view makes alias readonly once a second sub-field is picked,
        so it can't be typed into at all for a multi-column line."""
        model = self.env["ir.model"]._get("res.partner")
        ir_fields = self.env["ir.model.fields"]

        def field(name):
            return ir_fields.search(
                [("model_id", "=", model.id), ("name", "=", name)], limit=1
            )

        with Form(self.env["mystic.report.field.export.gs"]) as form:
            form.name = "Alias Readonly"
            form.model_id = model
            form.date_field_id = field("create_date")
            form.period_type = "this_month"
            with form.field_line_ids.new() as line:
                line.field_id = field("parent_id")
                line.sub_field_ids.add(field("name"))
                line.sub_field_ids.add(field("ref"))
                with self.assertRaises(AssertionError):
                    line.alias = "Company"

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

    def _create_datetime_export(self, **line_vals):
        model = self.env["ir.model"]._get("res.partner")
        create_date_field = self.env["ir.model.fields"].search(
            [("model_id", "=", model.id), ("name", "=", "create_date")],
            limit=1,
        )
        return self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Datetime Export",
                "model_id": model.id,
                "date_field_id": create_date_field.id,
                "period_type": "this_month",
                "field_line_ids": [
                    Command.create({"field_id": create_date_field.id, **line_vals}),
                ],
            }
        )

    def test_datetime_columns_formatted_per_line(self):
        export = self._create_datetime_export(export_tz="Europe/Kyiv")
        kyiv_line = export.field_line_ids
        self.env["mystic.report.field.export.gs.field"].create(
            {
                "mystic_export_id": export.id,
                "field_id": kyiv_line.field_id.id,
                "sequence": kyiv_line.sequence + 1,
            }
        )
        partner = self.env["res.partner"].create({"name": "Datetime Export Test"})

        data, __ = export._prepare_export_data()

        # Line without timezone and format keeps the previous output
        self.assertEqual(
            data[partner.id],
            [
                export._serialize_value(
                    partner.create_date, options={"tz": "Europe/Kyiv"}
                ),
                partner.create_date.isoformat(),
            ],
        )

    def _create_selection_export(self, **vals):
        model = self.env["ir.model"]._get("res.partner")
        create_date_field = self.env["ir.model.fields"].search(
            [("model_id", "=", model.id), ("name", "=", "create_date")],
            limit=1,
        )
        type_field = self.env["ir.model.fields"].search(
            [("model_id", "=", model.id), ("name", "=", "type")], limit=1
        )
        return self.env["mystic.report.field.export.gs"].create(
            {
                "name": "Selection Export",
                "model_id": model.id,
                "date_field_id": create_date_field.id,
                "period_type": "this_month",
                "field_line_ids": [Command.create({"field_id": type_field.id})],
                **vals,
            }
        )

    def test_selection_exports_raw_value_by_default(self):
        export = self._create_selection_export()
        partner = self.env["res.partner"].create(
            {"name": "Selection Export Test", "type": "contact"}
        )

        data, __ = export._prepare_export_data()

        self.assertEqual(data[partner.id], ["contact"])

    def test_selection_exports_label_when_localized(self):
        export = self._create_selection_export(
            use_localized_values=True, export_lang="en_US"
        )
        partner = self.env["res.partner"].create(
            {"name": "Selection Export Test", "type": "contact"}
        )

        data, __ = export._prepare_export_data()

        self.assertEqual(data[partner.id], ["Contact"])
