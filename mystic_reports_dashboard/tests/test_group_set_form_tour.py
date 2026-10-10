# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import odoo.tests


@odoo.tests.tagged("post_install", "-at_install")
class TestGroupSetFormTour(odoo.tests.HttpCase):
    """The group set form draws the line kinds in a real browser."""

    def test_a_line_of_several_selection_values(self):
        field_type = self.env["ir.model.fields"]._get("res.partner", "type")
        group_set = self.env["dataviz.group.set"].create(
            {
                "name": "Tour types",
                "target_type": "selection",
                "model_id": field_type.model_id.id,
                "field_id": field_type.id,
                "line_ids": [(0, 0, {"selection_value": "invoice,delivery"})],
            }
        )
        self.start_tour("/odoo", "group_set_selection_values_tour", login="admin")

        group_set.invalidate_recordset()
        self.assertEqual(group_set.line_ids.selection_value, "invoice,other")

    def test_a_record_with_its_subtree(self):
        company = self.env["res.partner"].create(
            {"name": "Tour Co", "is_company": True}
        )
        group_set = self.env["dataviz.group.set"].create(
            {
                "name": "Tour partners",
                "target_type": "many2one",
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "line_ids": [(0, 0, {"record_id": company.id})],
            }
        )
        self.start_tour("/odoo", "group_set_tree_tour", login="admin")

        group_set.invalidate_recordset()
        self.assertEqual(group_set.line_ids.tree, "subtree")
