from lxml import html

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestMysticFilter(TransactionCase):
    """Widgets show records matching their domain and all their filters."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.viewer = cls.env["res.users"].create(
            {
                "name": "Viewer",
                "login": "filter_viewer",
                "email": "filter_viewer@example.com",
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
        cls.dashboard = cls._create_dashboard("Partners")
        cls.widget = cls._create_widget(cls.dashboard, name="By country")

    @classmethod
    def _create_dashboard(cls, name):
        return cls.env["mystic.dashboard"].create(
            {"name": name, "visibility": "public"}
        )

    @classmethod
    def _create_widget(cls, dashboard, **vals):
        return (
            cls.env["mystic.dashboard.widget"]
            .with_context(default_dashboard_id=dashboard.id)
            .create(
                {
                    "name": "Partners by country",
                    "widget_type": "chart",
                    "chart_type": "bar",
                    "model_id": cls.partner_model.id,
                    "model_name": "res.partner",
                    "domain": f"[('id', 'in', {cls.partners.ids})]",
                    "x_axis_field_id": cls.env["ir.model.fields"]
                    ._get("res.partner", "country_id")
                    .id,
                    "y_axis_aggregation": "count",
                    **vals,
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
        # Restored, an archived widget would show what the filter kept out
        self.widget.active = False

        with self.assertRaisesRegex(UserError, "By country"):
            self.kyiv.unlink()

        self.widget.filter_ids = False
        self.kyiv.unlink()
        self.assertFalse(self.kyiv.exists())

    def test_a_filter_a_multi_source_widget_uses_cannot_be_deleted(self):
        self.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Partners and rates",
                "data_source_ids": [
                    Command.create(
                        {
                            "label": "Partners",
                            "model_id": self.partner_model.id,
                            "date_field_id": self.env["ir.model.fields"]
                            ._get("res.partner", "create_date")
                            .id,
                            "filter_ids": [Command.set(self.kyiv.ids)],
                        }
                    )
                ],
            }
        )

        with self.assertRaisesRegex(UserError, "Partners and rates / Partners"):
            self.kyiv.unlink()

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

    def test_converting_the_domain_to_a_filter_keeps_the_records_shown(self):
        self.widget.domain = (
            f"[('id', 'in', {self.partners.ids}), ('country_id.code', '=', 'UA')]"
        )
        self.widget.filter_ids = self.kyiv
        action = self.widget.action_convert_to_filter()

        # The form shows the domain read-only; one sent anyway is not taken
        converted = (
            self.env["mystic.filter"]
            .with_context(**action["context"])
            .create({"name": "Ours", "domain": "[]"})
        )

        self.assertEqual(self._shown(self.widget), self.partners[:2])
        self.assertEqual(self.widget.filter_ids, self.kyiv | converted)
        self.assertEqual(self.widget.domain, "[]")

    def test_a_filter_counts_the_widgets_naming_it_and_their_dashboards(self):
        second = self._create_dashboard("Second")
        archived = self._create_dashboard("Archived")
        widgets = (
            self.widget
            | self._create_widget(self.dashboard)
            | self._create_widget(second)
            | self._create_widget(archived)
        )
        widgets.filter_ids = self.kyiv
        self._create_widget(self.dashboard, filter_ids=self.ukrainian.ids)
        archived.active = False

        self.assertEqual(self.kyiv.widget_count, 4)
        self.assertEqual(self.kyiv.dashboard_count, 2)
        listed = self.kyiv.action_view_widgets()
        self.assertEqual(
            self.env[listed["res_model"]].search(listed["domain"]), widgets
        )
        listed = self.kyiv.action_view_dashboards()
        self.assertEqual(
            self.env[listed["res_model"]].search(listed["domain"]),
            self.dashboard | second,
        )

    def _user(self, login, group):
        return self.env["res.users"].create(
            {
                "name": login,
                "login": login,
                "groups_id": [
                    (6, 0, [self.env.ref(f"mystic_reports_dashboard.{group}").id])
                ],
            }
        )

    def test_only_administrators_edit_filters(self):
        manager = self._user("filter_manager", "group_mystic_dashboard_manager")
        admin = self._user("filter_admin", "group_mystic_dashboard_admin")

        with self.assertRaises(AccessError):
            self.kyiv.with_user(manager).domain = "[]"
        self.kyiv.with_user(admin).domain = "[('name', 'like', 'Lviv')]"

    def test_each_change_is_kept_with_its_author_and_values(self):
        admin = self._user("filter_admin", "group_mystic_dashboard_admin")
        kyiv = self.kyiv.with_user(admin)

        kyiv.name = "Kyiv city"
        kyiv.domain = "[('name', 'like', 'Kyiv')]"
        kyiv.domain = "[('name', '=', 'Kyiv A')]"

        history = self.kyiv.history_ids
        self.assertEqual(history.mapped("summary"), ["Domain", "Name", "Created"])
        self.assertEqual(
            [(h.old_domain, h.new_domain) for h in history],
            [
                ("[('name', 'like', 'Kyiv')]", "[('name', '=', 'Kyiv A')]"),
                ("[('name', 'like', 'Kyiv')]", "[('name', 'like', 'Kyiv')]"),
                (False, "[('name', 'like', 'Kyiv')]"),
            ],
        )
        self.assertEqual(history[1].old_name, "Kyiv")
        self.assertEqual(history[1].new_name, "Kyiv city")
        self.assertEqual(history[:2].create_uid, admin)

    def test_the_chatter_notes_each_change_with_a_link_to_it(self):
        admin = self._user("filter_admin", "group_mystic_dashboard_admin")
        kyiv = self.kyiv.with_user(admin)
        messages = self.kyiv.message_ids

        kyiv.write({"name": "Kyiv city", "domain": "[('name', '=', 'Kyiv A')]"})
        kyiv.name = "Kyiv city"  # Unchanged: no note

        note = self.kyiv.message_ids - messages
        self.assertEqual(note.author_id, admin.partner_id)
        body = html.fromstring(note.body)
        self.assertEqual(body.text_content(), "Changed Name, Domain (View)")
        [link] = body.xpath("//a")
        self.assertEqual(
            (link.get("data-oe-model"), int(link.get("data-oe-id")), link.text),
            ("mystic.filter.history", self.kyiv.history_ids[0].id, "View"),
        )

    def test_a_reader_comments_on_a_filter(self):
        self.kyiv.with_user(self.viewer).message_post(
            body="Lviv too?", message_type="comment", subtype_xmlid="mail.mt_note"
        )

        self.assertIn("Lviv too?", self.kyiv.message_ids[0].body)
