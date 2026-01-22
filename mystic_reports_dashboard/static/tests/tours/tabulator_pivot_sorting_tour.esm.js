/** @odoo-module **/

/**
 * Test Tour: Tabulator Pivot Sorting Behavior
 *
 * Verifies conditional sorting logic:
 * - Flat pivot (single dimension, no subtotals): data columns ARE sortable
 * - Hierarchical pivot (2+ dimensions, has subtotals): data columns are NOT sortable
 *
 * This is critical because sorting would break hierarchical grouping structure.
 */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("tabulator_pivot_sorting_tour", {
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
            content: "Wait for dashboard to render with all widgets",
            trigger: ".o_mystic_dashboard",
        },
        // =========================================================================
        // FLAT PIVOT: Verify sorting IS enabled
        // Widget: "Flat Pivot (Sortable)" - single dimension, no subtotals
        // =========================================================================
        {
            content: "Wait for flat pivot to render",
            trigger: '.o_dashboard_widget .tabulator',
        },
        {
            content: "Verify flat pivot has sortable data columns",
            trigger: ".o_mystic_dashboard",
            run: function () {
                // Find the flat pivot widget by title
                const flatPivotWidget = Array.from(
                    document.querySelectorAll(".o_dashboard_widget")
                ).find(w => {
                    const title = w.querySelector(".o_widget_title_wrapper h6");
                    return title && title.textContent.includes("Flat Pivot");
                });

                if (!flatPivotWidget) {
                    throw new Error("Flat Pivot widget not found");
                }

                // Check that data columns (not label columns) are sortable
                const sortableDataCols = flatPivotWidget.querySelectorAll(
                    ".tabulator-col.tabulator-col-data.tabulator-sortable"
                );

                if (sortableDataCols.length === 0) {
                    throw new Error(
                        "Flat pivot should have sortable data columns, but none found. " +
                        "Expected: data columns with .tabulator-sortable class"
                    );
                }
            },
        },
        // =========================================================================
        // HIERARCHICAL PIVOT: Verify sorting is DISABLED
        // Widget: "Hierarchical Pivot (No Sort)" - 2 dimensions, has subtotals
        // =========================================================================
        {
            content: "Verify hierarchical pivot does NOT have sortable data columns",
            trigger: ".o_mystic_dashboard",
            run: function () {
                // Find the hierarchical pivot widget by title
                const hierPivotWidget = Array.from(
                    document.querySelectorAll(".o_dashboard_widget")
                ).find(w => {
                    const title = w.querySelector(".o_widget_title_wrapper h6");
                    return title && title.textContent.includes("Hierarchical Pivot");
                });

                if (!hierPivotWidget) {
                    throw new Error("Hierarchical Pivot widget not found");
                }

                // Check that data columns are NOT sortable
                const sortableDataCols = hierPivotWidget.querySelectorAll(
                    ".tabulator-col.tabulator-col-data.tabulator-sortable"
                );

                if (sortableDataCols.length > 0) {
                    throw new Error(
                        "Hierarchical pivot should NOT have sortable data columns, but found " +
                        sortableDataCols.length + ". Sorting breaks hierarchical grouping."
                    );
                }

                // Verify there ARE data columns (just not sortable)
                const dataCols = hierPivotWidget.querySelectorAll(
                    ".tabulator-col.tabulator-col-data"
                );
                if (dataCols.length === 0) {
                    throw new Error(
                        "Hierarchical pivot should have data columns (just not sortable)"
                    );
                }
            },
        },
        // =========================================================================
        // Verify subtotal rows exist in hierarchical pivot
        // =========================================================================
        {
            content: "Verify hierarchical pivot has subtotal rows",
            trigger: ".o_mystic_dashboard",
            run: function () {
                const hierPivotWidget = Array.from(
                    document.querySelectorAll(".o_dashboard_widget")
                ).find(w => {
                    const title = w.querySelector(".o_widget_title_wrapper h6");
                    return title && title.textContent.includes("Hierarchical Pivot");
                });

                if (!hierPivotWidget) {
                    throw new Error("Hierarchical Pivot widget not found");
                }

                // Check for subtotal rows
                const subtotalRows = hierPivotWidget.querySelectorAll(
                    ".tabulator-row-subtotal"
                );

                if (subtotalRows.length === 0) {
                    throw new Error(
                        "Hierarchical pivot should have subtotal rows (.tabulator-row-subtotal), " +
                        "but none found. This indicates the grouping structure is not being generated."
                    );
                }
            },
        },
    ],
});
