/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

const WIDGET = '.o_dashboard_widget:contains("Share Tour Pivot")';
const MEASURES = '.o_field_widget[name="pivot_measure_ids"]';
// The measure's dialog, over the widget form that lists the measures
const MEASURE_DIALOG = '.modal:not(:has(.o_field_widget[name="pivot_measure_ids"]))';
const CONDITION = '.o_field_widget[name="condition"] .o_domain_selector';

registry.category("web_tour.tours").add("pivot_share_tour", {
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
            content: "Dashboards",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Open the tour dashboard",
            trigger: '.o_list_view .o_data_row:contains("Share Tour Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "The share reads as a percent, the counts behind it on hover",
            trigger: `${WIDGET} td.mystic-table-value-cell[title="1 / 4"]:contains("25%")`,
        },
        {
            // The widget's buttons are shown on hover, which the tour cannot do
            content: "Edit the widget",
            trigger: `${WIDGET} .o_widget_edit_btn:not(:visible)`,
            run: "click",
        },
        {
            content: "Open the % Matching measure",
            trigger: `${MEASURES} .o_data_row:contains("% Matching") td[name="aggregation"]`,
            run: "click",
        },
        {
            content: "Its form holds the condition's editor",
            trigger: `${MEASURE_DIALOG} ${CONDITION}`,
        },
        {
            content: "Leave the measure unchanged",
            trigger: `${MEASURE_DIALOG} .o_form_button_cancel`,
            run: "click",
        },
        {
            content: "The widget form stays open",
            trigger: `body:not(:has(${CONDITION})) .modal ${MEASURES}`,
        },
        {
            content: "Leave the widget form unchanged",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "Back on the dashboard",
            trigger: "body:not(:has(.modal)) .o_mystic_dashboard",
        },
    ],
});
