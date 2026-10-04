/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("add_to_dashboard_tour", {
    test: true,
    steps: () => [
        {
            content: "The pivot is grouped by country from its action's context",
            trigger: ".o_pivot_view .o_pivot tbody .o_pivot_header_cell_closed",
        },
        {
            content: "Open the cog menu",
            trigger: ".o_cp_action_menus button",
            run: "click",
        },
        {
            content: "Add to a Mystic dashboard",
            trigger: ".o_mystic_add_to_dashboard",
            run: "click",
        },
        {
            content: "The dialog offers the dashboard",
            trigger:
                ".o_mystic_add_to_dashboard_dialog select:has(option:contains('Tour Test Dashboard'))",
        },
        {
            content: "Add it",
            trigger: ".o_mystic_add_to_dashboard_confirm",
            run: "click",
        },
        {
            content: "The widget's form opens, named after the action, grouped as the pivot was",
            trigger:
                ".o_dialog .o_form_view:has(.o_field_widget[name='name'] input:value('Partners pivot')) .o_field_widget[name='pivot_dimension_ids']:contains('Country')",
        },
        {
            content: "Rename it there",
            trigger: ".o_dialog .o_form_view .o_field_widget[name='name'] input",
            run: "edit Partners by country",
        },
        {
            content: "Save",
            trigger: ".o_dialog .o_form_button_save",
            run: "click",
        },
        {
            content: "The form is closed",
            trigger: "body:not(:has(.o_dialog .o_form_view))",
        },
    ],
});
