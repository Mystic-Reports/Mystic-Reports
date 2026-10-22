from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestMysticFilter(TransactionCase):
    """A widget shows the records matching its own domain and every filter it
    names; a filter stays usable by the widgets naming it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.viewer = cls.env["res.users"].create(
            {
                "name": "Viewer",
                "login": "filter_viewer",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref(
                                "mystic_reports_dashboard.group_mystic_dashboard_viewer"
                            ).id
                        ],
                    )
                ],
            }
        )
        ua, de = cls.env.ref("base.ua"), cls.env.ref("base.de")
        cls.partners = cls.env["res.partner"].create(
            [
                {"name": "Kyiv A", "country_id": ua.id, "user_id": cls.viewer.id},
                {"name": "Kyiv B", "country_id": ua.id},
                {"name": "Lviv", "country_id": ua.id, "user_id": cls.viewer.id},
                {"name": "Kyiv C", "country_id": de.id, "user_id": cls.viewer.id},
            ]
        )
        cls.partner_model = cls.env["ir.model"]._get("res.partner")
        Filter = cls.env["mystic.filter"]
        cls.ukrainian = Filter.create(
            {
                "name": "Ukrainian",
                "model_id": cls.partner_model.id,
                "domain": "[('country_id.code', '=', 'UA')]",
            }
        )
        cls.kyiv = Filter.create(
            {
                "name": "Kyiv",
                "model_id": cls.partner_model.id,
                "domain": "[('name', 'like', 'Kyiv')]",
            }
        )
        cls.mine = Filter.create(
            {
                "name": "Mine",
                "model_id": cls.partner_model.id,
                "domain": "[('user_id', '=', uid)]",
            }
        )
        dashboard = cls.env["mystic.dashboard"].create(
            {"name": "Partners", "visibility": "public"}
        )
        cls.widget = (
            cls.env["mystic.dashboard.widget"]
            .with_context(default_dashboard_id=dashboard.id)
            .create(
                {
                    "name": "By country",
                    "widget_type": "chart",
                    "chart_type": "bar",
                    "model_id": cls.partner_model.id,
                    "model_name": "res.partner",
                    "domain": f"[('id', 'in', {cls.partners.ids})]",
                    "x_axis_field_id": cls.env["ir.model.fields"]
                    ._get("res.partner", "country_id")
                    .id,
                    "y_axis_aggregation": "count",
                }
            )
        )

    def _shown(self, widget):
        return widget.env["res.partner"].search(widget._build_domain())

    def test_a_widget_shows_records_matching_its_domain_and_all_its_filters(self):
        self.widget.filter_ids = self.ukrainian | self.kyiv

        self.assertEqual(self._shown(self.widget), self.partners[:2])

    def test_uid_in_a_filter_names_the_viewer(self):
        self.widget.filter_ids = self.mine | self.ukrainian
        widget = self.widget.with_user(self.viewer)

        data = widget.get_widget_data()

        self.assertEqual(self._shown(widget), self.partners[0] | self.partners[2])
        self.assertEqual(data["datasets"][0]["data"], [2])

    def test_a_widget_takes_only_filters_of_its_model(self):
        countries = self.env["mystic.filter"].create(
            {
                "name": "Countries",
                "model_id": self.env["ir.model"]._get("res.country").id,
                "domain": "[]",
            }
        )

        with self.assertRaises(ValidationError):
            self.widget.filter_ids = self.ukrainian | countries

    def test_a_filter_in_use_keeps_its_model(self):
        named = self.env["mystic.filter"].create(
            {
                "name": "Named",
                "model_id": self.partner_model.id,
                "domain": "[('name', '!=', False)]",
            }
        )
        country_model = self.env["ir.model"]._get("res.country")
        self.widget.filter_ids = named

        with self.assertRaises(ValidationError):
            named.model_id = country_model

        self.widget.filter_ids = False
        named.model_id = country_model
        self.assertEqual(named.model_name, "res.country")

    def test_a_filter_in_use_cannot_be_deleted(self):
        self.widget.filter_ids = self.kyiv
        # An archived widget would show what the filter kept out once restored
        self.widget.active = False

        with self.assertRaisesRegex(UserError, "By country"):
            self.kyiv.unlink()

        self.widget.filter_ids = False
        self.kyiv.unlink()
        self.assertFalse(self.kyiv.exists())

    def test_a_filter_naming_a_field_its_model_lacks_is_refused(self):
        with self.assertRaises(ValidationError):
            self.env["mystic.filter"].create(
                {
                    "name": "Broken",
                    "model_id": self.partner_model.id,
                    "domain": "[('no_such_field', '=', 1)]",
                }
            )

    def test_changing_the_widget_model_drops_its_filters(self):
        self.widget.filter_ids = self.kyiv
        form = Form(self.widget)

        form.model_id = self.env["ir.model"]._get("res.country")

        self.assertFalse(form.filter_ids)
