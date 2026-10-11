/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

const LINE = '.o_field_widget[name="color_ids"] .o_data_row';
const COLOR = `${LINE} .o_field_widget[name="color"]`;
const DARK = `${LINE} .o_field_widget[name="dark_color"]`;

registry.category("web_tour.tours").add("palette_form_tour", {
    url: "/odoo",
    steps: () => [
        {
            content: "Open the apps menu",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Mystic Dashboards",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Configuration",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_configuration"]',
            run: "click",
        },
        {
            content: "Palettes",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_palettes"]',
            run: "click",
        },
        {
            // The dashboards' list stays on screen until the palettes' loads
            content: "A new palette",
            trigger: '.o_control_panel:has(.o_breadcrumb:contains("Palettes")) .o_list_button_add',
            run: "click",
        },
        {
            content: "Name it",
            trigger: '.o_field_widget[name="name"] input',
            run: "edit Tour Codes",
        },
        {
            content: "Add a colour",
            trigger: '.o_field_widget[name="color_ids"] .o_field_x2many_list_row_add a',
            run: "click",
        },
        {
            content: "Type its code, in capitals and without the hash",
            trigger: `${COLOR} input[type="text"]`,
            run: "edit C9DAF8 && press Tab",
        },
        {
            content: "The code is stored as #c9daf8",
            trigger: `${COLOR} .o_mystic_color_swatch[style*="#c9daf8"]`,
        },
        {
            content: "Type something that is no colour code",
            trigger: `${DARK} input[type="text"]`,
            run: "edit red && press Tab",
        },
        {
            content: "It is refused",
            trigger: `${DARK}.o_field_invalid`,
        },
        {
            content: "A three-digit code is spelled out",
            trigger: `${DARK} input[type="text"]`,
            run: "edit #abc && press Tab",
        },
        {
            content: "The dark mode colour is #aabbcc",
            trigger: `${DARK}:not(.o_field_invalid) .o_mystic_color_swatch[style*="#aabbcc"]`,
        },
        {
            content: "Save",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "Saved",
            trigger: ".o_form_saved",
        },
    ],
});
