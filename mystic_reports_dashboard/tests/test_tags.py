from odoo import Command
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestTags(TransactionCase):
    def test_a_manager_finds_records_by_tag(self):
        """Tags can be made for each of the three models, from its own form;
        the search panels read the tags and the models as the user, who is no
        administrator."""
        partner_model = self.env["ir.model"]._get("res.partner")
        manager = new_test_user(
            self.env,
            login="tags_manager",
            groups="mystic_reports_dashboard.group_mystic_dashboard_manager",
        )
        for model, vals, category, value in [
            (
                "mystic.filter",
                {"name": "Tagged", "model_id": partner_model.id},
                "model_id",
                partner_model.id,
            ),
            ("mystic.period", {"kind": "previous"}, "kind", "previous"),
            (
                "dataviz.group.set",
                {"name": "Tagged", "model_id": partner_model.id},
                "model_id",
                partner_model.id,
            ),
        ]:
            with self.subTest(model=model):
                # As the form's tags field makes one
                tag = (
                    self.env["generic.tag"]
                    .with_context(default_model=model)
                    .create({"name": "Weekly"})
                )
                self.env[model].create({**vals, "tag_ids": [Command.link(tag.id)]})

                Model = self.env[model].with_user(manager)
                tags = Model.search_panel_select_multi_range(
                    "tag_ids", enable_counters=True
                )["values"]
                self.assertEqual([t["__count"] for t in tags if t["id"] == tag.id], [1])
                categories = Model.search_panel_select_range(category)["values"]
                self.assertIn(value, [c["id"] for c in categories])
