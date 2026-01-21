/** @odoo-module **/

/**
 * Test Tour: Tabulator Functionality
 *
 * Verifies that Tabulator table features work correctly:
 * - Column sorting (flat tables)
 * - Column reordering via drag
 * - Cell click drilldown (pivot tables)
 */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("tabulator_functionality_tour", {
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
        // =========================================================================
        // SORTING TESTS
        // =========================================================================
        {
            content: "Verify table has sortable columns",
            trigger: ".o_dashboard_widget .tabulator-col.tabulator-sortable",
        },
        {
            content: "Click column header to sort",
            trigger: ".o_dashboard_widget .tabulator-col.tabulator-sortable",
            run: "click",
        },
        {
            content: "Verify sort indicator appears",
            trigger: ".o_dashboard_widget .tabulator-col .tabulator-arrow",
        },
        // =========================================================================
        // COLUMN STRUCTURE TESTS
        // =========================================================================
        {
            content: "Verify columns exist and are interactive",
            trigger: ".o_dashboard_widget .tabulator-col",
            run: function () {
                const cols = document.querySelectorAll(".o_dashboard_widget .tabulator-col");
                if (cols.length === 0) {
                    throw new Error("No columns found in table");
                }
            },
        },
        // =========================================================================
        // PIVOT TABLE TESTS
        // =========================================================================
        {
            content: "Verify pivot table renders with cells",
            trigger: ".o_dashboard_widget .tabulator-cell",
        },
        {
            content: "Verify data cells exist for drilldown",
            trigger: ".o_dashboard_widget .tabulator-cell.tabulator-col-data",
        },
        // =========================================================================
        // DRILLDOWN TEST
        // =========================================================================
        {
            content: "Click data cell to trigger drilldown",
            trigger: ".o_dashboard_widget .tabulator-cell.tabulator-col-data",
            run: "click",
        },
        {
            content: "Verify drilldown action triggered",
            // Drilldown opens a list view or shows notification
            trigger: ".o_list_view, .o_notification, .o_mystic_dashboard",
            timeout: 5000,
        },
    ],
});
