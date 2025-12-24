/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("dashboard_render_tour", {
    test: true,
    url: "/web",
    steps: () => [
        {
            content: "Open Mystic Dashboards menu",
            trigger: 'a[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Click on Dashboards submenu",
            trigger: 'a[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Wait for dashboard list to load",
            trigger: ".o_list_view",
        },
        {
            content: "Find and verify Tour Test Dashboard exists",
            trigger: '.o_list_view .o_data_row:contains("Tour Test Dashboard")',
        },
        {
            content: "Click View button for Tour Test Dashboard",
            trigger: '.o_list_view .o_data_row:contains("Tour Test Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "Wait for dashboard action to load",
            trigger: ".o_mystic_dashboard",
        },
        {
            content: "Verify dashboard header is present",
            trigger: '.o_mystic_dashboard_header h2:contains("Tour Test Dashboard")',
        },
        {
            content: "Verify dashboard content area exists",
            trigger: ".o_mystic_dashboard_content",
        },
        {
            content: "Verify chart widget is rendered",
            trigger: '.o_dashboard_widget:contains("Partners by Country (Bar)")',
        },
        {
            content: "Verify table widget is rendered",
            trigger: '.o_dashboard_widget:contains("Partner Contact List")',
        },
        {
            content: "Verify pivot widget is rendered",
            trigger: '.o_dashboard_widget:contains("Partners by Country × Quarter")',
        },
        {
            content: "Verify static text widget is rendered",
            trigger: 'h1:contains("Dashboard Analytics")',
        },
        {
            content: "Verify multi-widget is rendered",
            trigger: '.o_dashboard_widget:contains("Growth Metrics Over Time")',
        },
        {
            content: "Verify config panel button exists",
            trigger: ".o_mystic_dashboard_header button:has(i.fa-calendar)",
        },
        {
            content: "Verify print button exists",
            trigger: '.o_mystic_dashboard_header button:contains("Print Dashboard")',
        },
        {
            content: "Verify fullscreen button exists",
            trigger: ".o_mystic_dashboard_header button:has(i.fa-expand)",
        },
    ],
});
