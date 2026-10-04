/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("view_dataset_tour", {
    test: true,
    steps: () => [
        {
            content: "Switch to the cards",
            trigger: ".o_cp_switch_buttons .o_switch_view.o_kanban",
            run: "click",
        },
        {
            content: "Open the dashboard",
            trigger:
                '.o_kanban_record:contains("Dataset Tour Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "The chart is drawn",
            trigger: '.o_dashboard_widget:contains("Partners by country") canvas',
        },
        {
            // The widget's buttons are shown on hover, which the tour cannot do
            content: "View the dataset",
            trigger:
                '.o_dashboard_widget:contains("Partners by country") .o_widget_dataset_btn:not(:visible)',
            run: "click",
        },
        {
            content: "The graph view opens, named after the widget",
            trigger: ".o_graph_view .o_graph_canvas_container canvas",
        },
        {
            content: "under the widget's name",
            trigger: '.o_breadcrumb:contains("Partners by country")',
        },
    ],
});
