/** @odoo-module **/

import {Component} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";

const LAYOUT_KINDS = [
    {kind: "screen", label: _t("Screen"), icon: "fa-desktop"},
    {kind: "print", label: _t("Print"), icon: "fa-print"},
];

const ADD_ACTIONS = [
    {method: "action_add_widget", label: _t("Add widget"), icon: "fa-plus"},
    {
        method: "action_add_static_widget",
        label: _t("Add static widget"),
        icon: "fa-code",
    },
    {
        method: "action_add_multi_widget",
        label: _t("Add multi-source widget"),
        icon: "fa-random",
    },
    {
        method: "action_add_existing_widget",
        label: _t("Add existing widget"),
        icon: "fa-clone",
        library: true,
    },
];

/**
 * The side panel of the layout editor: which layout is edited, what can be
 * done to it, and the widgets waiting to be placed.
 *
 * Dragging out of the palette is the grid's gesture, so the panel only hands
 * the pointer event back.
 */
export class DashboardLayoutPanel extends Component {
    static template = "mystic_reports_dashboard.DashboardLayoutPanel";
    static props = {
        layout: Object,
        editContent: Boolean,
        showWidgetLibrary: {type: Boolean, optional: true},
        unplacedWidgets: Array,
        onSwitchLayoutKind: Function,
        onPageSetup: Function,
        onTidyUp: Function,
        onClearPlacements: Function,
        onPlaceAll: Function,
        onAddItem: Function,
        onSave: Function,
        onPaletteDrag: Function,
        onRemoveItem: Function,
        onEditWidget: Function,
        onDuplicateItem: Function,
    };

    setup() {
        this.layoutKinds = LAYOUT_KINDS;
    }

    /**
     * The other layouts a waiting widget is placed in; a widget in none can
     * be removed from the dashboard.
     *
     * @param {Object} widget
     * @returns {Object[]} entries of LAYOUT_KINDS
     */
    otherLayouts(widget) {
        return LAYOUT_KINDS.filter(
            (item) =>
                item.kind !== this.props.layout.kind &&
                (widget.placed_in || []).includes(item.kind)
        );
    }

    get addActions() {
        return ADD_ACTIONS.filter(
            (action) => !action.library || this.props.showWidgetLibrary
        );
    }
}
