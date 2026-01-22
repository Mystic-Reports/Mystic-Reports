/** @odoo-module **/

/**
 * Test Tour: Tabulator Library Loading
 *
 * Verifies that the Tabulator third-party library loads correctly and
 * integrates with the OWL component system.
 *
 * Checks:
 * - window.Tabulator global is available
 * - .tabulator element renders inside table widgets
 * - Basic table structure (header, tableholder) is present
 */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("tabulator_library_tour", {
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
            content: "Open Tabulator Test Dashboard",
            trigger: '.o_list_view .o_data_row:contains("Tabulator Test Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "Wait for dashboard to render",
            trigger: ".o_mystic_dashboard",
        },
        // Verify Tabulator library loaded
        {
            content: "Verify Tabulator global is available",
            trigger: ".o_mystic_dashboard",
            run: function () {
                if (typeof window.Tabulator === "undefined") {
                    throw new Error("Tabulator library not loaded - window.Tabulator is undefined");
                }
            },
        },
        // Verify table widgets render with Tabulator
        {
            content: "Verify Tabulator container exists",
            trigger: ".o_dashboard_widget .mystic-tabulator-container",
        },
        {
            content: "Verify Tabulator element is rendered",
            trigger: ".o_dashboard_widget .tabulator",
        },
        {
            content: "Verify Tabulator header exists",
            trigger: ".o_dashboard_widget .tabulator-header",
        },
        {
            content: "Verify Tabulator has columns",
            trigger: ".o_dashboard_widget .tabulator-col",
        },
        {
            content: "Verify Tabulator tableholder exists",
            trigger: ".o_dashboard_widget .tabulator-tableholder",
        },
        {
            content: "Verify Tabulator has data rows",
            trigger: ".o_dashboard_widget .tabulator-row",
        },
        // Verify Tabulator fills container width
        {
            content: "Verify Tabulator width matches container",
            trigger: ".o_dashboard_widget .tabulator",
            run: function () {
                const tabulator = document.querySelector(".o_dashboard_widget .tabulator");
                const container = tabulator?.closest(".mystic-tabulator-container");
                if (container && tabulator) {
                    const containerWidth = container.offsetWidth;
                    const tabulatorWidth = tabulator.offsetWidth;
                    // Allow 5px tolerance
                    if (Math.abs(containerWidth - tabulatorWidth) > 5) {
                        throw new Error(
                            `Tabulator width (${tabulatorWidth}px) doesn't match container (${containerWidth}px)`
                        );
                    }
                }
            },
        },
    ],
});
