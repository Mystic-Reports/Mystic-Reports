/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

/**
 * @param {String} name of the set to open
 * @returns {Object[]} steps from the home menu to that set's form
 */
function openGroupSet(name) {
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
            content: "Configuration",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_configuration"]',
            run: "click",
        },
        {
            content: "Group Sets",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_group_sets"]',
            run: "click",
        },
        {
            content: `Open ${name}`,
            trigger: `.o_list_view .o_data_row td:contains("${name}")`,
            run: "click",
        },
    ];
}

registry.category("web_tour.tours").add("group_set_selection_values_tour", {
    url: "/odoo",
    steps: () => [
        ...openGroupSet("Tour types"),
        {
            content: "The line names both values",
            trigger: ".o_form_view .o_data_row:contains('Invoice Address, Delivery Address') td[name='selection_value']",
            run: "click",
        },
        {
            content: "Edited, it is a multiple select with both values chosen",
            trigger: ".o_form_view .o_data_row select[multiple]",
            run() {
                const chosen = [...this.anchor.selectedOptions].map((o) => o.value);
                if (chosen.join(",") !== "invoice,delivery") {
                    throw new Error(`Chosen: ${chosen}`);
                }
            },
        },
    ],
});

registry.category("web_tour.tours").add("group_set_tree_tour", {
    url: "/odoo",
    steps: () => [
        ...openGroupSet("Tour partners"),
        {
            content: "Edit the record line's tree choice",
            trigger: ".o_form_view .o_data_row:contains('Tour Co') td[name='tree']",
            run: "click",
        },
        {
            // In edit the record's name sits in an input, out of :contains'
            // reach; the set has this one line
            content: "Take the whole subtree",
            trigger: ".o_form_view .o_data_row td[name='tree'] select",
            run: "selectByLabel Record and whole subtree",
        },
        {
            content: "Save the set",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "Saved, the row reads the choice",
            trigger: ".o_form_view .o_data_row:contains('Tour Co'):contains('Record and whole subtree')",
        },
    ],
});
