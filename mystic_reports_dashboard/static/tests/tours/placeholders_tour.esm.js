/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

// The dashboard's own custom range, in English (US) dates
const RANGE = "10/13/2026 06:00 – 10/14/2026 06:00";

/**
 * The steps opening the named dashboard from the home menu.
 *
 * @param {String} name
 * @returns {Object[]}
 */
function openDashboard(name) {
    return [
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
            content: `Open ${name}`,
            trigger: `.o_list_view .o_data_row:contains("${name}") button[name="action_view_dashboard"]`,
            run: "click",
        },
    ];
}

registry.category("web_tour.tours").add("placeholders_tour", {
    url: "/odoo",
    steps: () => {
        // The viewer's timezone is UTC
        const yesterday = luxon.DateTime.utc().minus({days: 1}).toFormat("MM/dd/yyyy");
        return [
            ...openDashboard("Placeholder Tour Dashboard"),
            {
                content: "The heading names the dashboard's range, and keeps an unknown name",
                trigger: `.o_dashboard_canvas p:contains("Report for ${RANGE} with {unknown} kept")`,
            },
            {
                content: "The note names the range too, having no name of its own",
                trigger: `.o_dashboard_widget_note:contains("Figures for ${RANGE}")`,
            },
            {
                content: "So does the table's title",
                trigger: `.o_widget_title_wrapper h6:contains("Hits / misses for ${RANGE}")`,
            },
            {
                content: "Open the period menu",
                trigger: ".o_dashboard_period_button",
                run: "click",
            },
            {
                content: "Leave the custom range",
                trigger: "#customPeriodCheck",
                run: "click",
            },
            {
                content: "Show yesterday",
                trigger: ".o_dashboard_period_content select:first:enabled",
                run: "select yesterday",
            },
            {
                content: "The heading names yesterday alone",
                trigger: `.o_dashboard_canvas p:contains("Report for ${yesterday} with")`,
            },
            {
                content: "The note names the period",
                trigger: '.o_dashboard_widget_note:contains("Figures for Yesterday")',
            },
            {
                content: "The title names yesterday",
                trigger: `.o_widget_title_wrapper h6:contains("Hits / misses for ${yesterday}")`,
            },
        ];
    },
});
