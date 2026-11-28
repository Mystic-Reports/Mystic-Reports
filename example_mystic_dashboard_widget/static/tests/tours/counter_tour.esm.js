import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("example_counter_tour", {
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
                '.o_kanban_record:contains("Example Counter Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "The counter is drawn in the common frame, beside its title",
            trigger:
                '.o_dashboard_widget.o_dashboard_example_counter_widget:contains("Countries of") .o_example_counter_value',
            run: "click",
        },
        {
            content: "Its drill-down opens the records",
            trigger: ".o_list_view",
        },
        {
            content: "Back to the dashboard",
            trigger: ".o_back_button, .breadcrumb-item a",
            run: "click",
        },
        {
            content: "Edit the layout",
            trigger: ".o_dashboard_edit_layout, button:contains('Edit')",
            run: "click",
        },
        {
            content: "The layout editor offers the kind's own Add button",
            trigger: ".o_dashboard_action_add_example_counter",
            run: "click",
        },
        {
            content: "which opens the kind's form",
            trigger: ".modal .o_form_view .o_field_widget[name='model_id'] input",
            run: "edit Country",
        },
        {
            content: "Pick a model",
            trigger:
                ".modal .o_field_widget[name='model_id'] .o-autocomplete--dropdown-item:contains('Country')",
            run: "click",
        },
        {
            content: "The form's preview draws the counter, unsaved",
            trigger: ".modal .o_widget_preview_field .o_example_counter_value",
        },
        {
            content: "Leave without adding it",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "The form is closed",
            trigger: "body:not(:has(.modal))",
        },
    ],
});
