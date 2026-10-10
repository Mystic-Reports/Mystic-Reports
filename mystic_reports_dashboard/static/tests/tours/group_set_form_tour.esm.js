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

const VALUES = ".o_form_view .o_data_row td[name='selection_value']";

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
            content: "Edited, both values are checked",
            trigger: `${VALUES} label:contains('Delivery Address') input`,
            run() {
                const checked = [...this.anchor.closest("td").querySelectorAll("label")]
                    .filter((label) => label.querySelector("input").checked)
                    .map((label) => label.textContent.trim());
                if (checked.join(", ") !== "Invoice Address, Delivery Address") {
                    throw new Error(`Checked: ${checked}`);
                }
            },
        },
        {
            content: "A plain click takes a value out",
            trigger: `${VALUES} label:contains('Delivery Address') input`,
            run: "click",
        },
        {
            content: "and another puts one in, keeping the rest",
            trigger: `${VALUES} label:contains('Other Address') input`,
            run: "click",
        },
        {
            content: "Save the set",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "The line names the values in the selection's order",
            trigger: ".o_form_view .o_data_row:contains('Invoice Address, Other Address')",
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
