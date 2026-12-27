/** @odoo-module **/

import {Component, onMounted, useEffect, useRef, useState} from "@odoo/owl";
import {PivotTable} from "@mystic_reports_dashboard/components/tables/pivot_table";
import {SimpleTable} from "@mystic_reports_dashboard/components/tables/simple_table";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";
import {pivotCellStyles} from "@mystic_reports_dashboard/utils/pivot_color_scale";

/**
 * The top of what can be seen of `el`: the lowest top edge among the window's
 * and those of the boxes around it that cut what overflows them. In a
 * fullscreen element, the boxes outside it cut nothing.
 *
 * @param {HTMLElement} el
 * @returns {Number}
 */
function visibleTop(el) {
    let top = 0;
    for (let node = el.parentElement; node; node = node.parentElement) {
        if (getComputedStyle(node).overflowY !== "visible") {
            top = Math.max(top, node.getBoundingClientRect().top + node.clientTop);
        }
        if (node === document.fullscreenElement) {
            break;
        }
    }
    return top;
}

/**
 * A table in a box of its own, which scrolls it. Its header row is held at
 * the top of what is seen of the table: of the box as it scrolls, and of the
 * page once it scrolls past the box's top, as it does a box growing with its
 * table.
 */
export class TableWidget extends Component {
    static template = "mystic_reports_dashboard.TableWidget";
    static components = {PivotTable, SimpleTable};
    static props = {
        widget: Object,
        data: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };

    setup() {
        // A pivot's figure opens its records; a preview's widget, not saved
        // yet, is told so instead
        this.drilldownService = useDrilldown();
        this.root = useRef("root");
        // Dark mode is a variable on the page, so the scale is read again
        // once the table is in it
        this.theme = useState({ready: false});
        onMounted(() => {
            this.theme.ready = true;
        });
        // What scrolls the box past its top may be any box around it, and a
        // scroll event does not bubble: all of them are caught on their way
        // down, once a frame
        useEffect(
            () => {
                let frame = 0;
                const schedule = () => {
                    frame ||= requestAnimationFrame(() => {
                        frame = 0;
                        this.keepHeadInView();
                    });
                };
                this.keepHeadInView();
                document.addEventListener("scroll", schedule, {capture: true, passive: true});
                window.addEventListener("resize", schedule);
                return () => {
                    cancelAnimationFrame(frame);
                    document.removeEventListener("scroll", schedule, {capture: true});
                    window.removeEventListener("resize", schedule);
                };
            },
            () => []
        );
    }

    /**
     * Hold the header row as far below the box's top as the page hides of
     * it. The header is sticky in the box, which still keeps it within its
     * table. Up to the box's height: further, nothing of the box is seen, and
     * a box scrolled far past needs no update on each frame.
     */
    keepHeadInView() {
        const box = this.root.el;
        const hidden = visibleTop(box) - box.getBoundingClientRect().top;
        const offset = Math.min(Math.max(hidden, 0), box.clientHeight);
        if (offset !== this.headOffset) {
            this.headOffset = offset;
            box.style.setProperty("--mystic-table-head-offset", `${offset}px`);
        }
    }

    onCellClick(target) {
        return this.drilldownService.drilldown(target);
    }

    // Shade of each figure of a pivot; null when no measure asks for one
    get cellStyles() {
        return pivotCellStyles(this.props.data, this.theme.ready ? this.root.el : null);
    }
}
