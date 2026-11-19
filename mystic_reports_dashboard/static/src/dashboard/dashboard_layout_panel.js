/** @odoo-module **/

import {Component, onWillUnmount, useState} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";

// The panel's width is the editor's setting, not the dashboard's: one key
// for every dashboard, in this browser
const PALETTE_WIDTH_KEY = "mystic_dashboard_palette_width";
const PALETTE_MIN_WIDTH = 180;
const PALETTE_MAX_WIDTH = 640;

const LAYOUT_KINDS = [
    {kind: "screen", label: _t("Screen"), icon: "fa-desktop"},
    {kind: "print", label: _t("Print"), icon: "fa-file-text-o"},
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
        this.addActions = ADD_ACTIONS;
        this.state = useState({width: this._storedWidth()});
        this.resizing = null;
        this._onResizeMove = this._onResizeMove.bind(this);
        this._onResizeEnd = this._onResizeEnd.bind(this);
        onWillUnmount(() => this._unbindResize());
    }

    get paletteStyle() {
        if (!this.state.width) {
            return "";
        }
        return `width: ${this.state.width}px; flex-basis: ${this.state.width}px;`;
    }

    _storedWidth() {
        const width = parseInt(localStorage.getItem(PALETTE_WIDTH_KEY), 10);
        return width > 0 ? this._clampWidth(width) : null;
    }

    _clampWidth(width) {
        const max = Math.min(PALETTE_MAX_WIDTH, Math.floor(window.innerWidth / 2));
        return Math.max(PALETTE_MIN_WIDTH, Math.min(max, width));
    }

    /**
     * Drag the panel's left edge: leftwards widens it. The pointer leaves
     * the thin handle at once, so the move and release are heard on the
     * window rather than on the handle.
     *
     * @param {PointerEvent} ev
     */
    startResize(ev) {
        this.resizing = {
            startX: ev.clientX,
            startWidth: ev.target.parentElement.getBoundingClientRect().width,
        };
        window.addEventListener("pointermove", this._onResizeMove);
        window.addEventListener("pointerup", this._onResizeEnd);
        window.addEventListener("pointercancel", this._onResizeEnd);
    }

    _onResizeMove(ev) {
        const {startX, startWidth} = this.resizing;
        this.state.width = this._clampWidth(startWidth + startX - ev.clientX);
    }

    _onResizeEnd() {
        this._unbindResize();
        if (this.state.width) {
            localStorage.setItem(PALETTE_WIDTH_KEY, String(this.state.width));
        }
    }

    _unbindResize() {
        this.resizing = null;
        window.removeEventListener("pointermove", this._onResizeMove);
        window.removeEventListener("pointerup", this._onResizeEnd);
        window.removeEventListener("pointercancel", this._onResizeEnd);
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
}
