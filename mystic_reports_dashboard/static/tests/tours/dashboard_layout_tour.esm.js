import {registry} from "@web/core/registry";

/**
 * Check that the sheet shown, wider than the window, keeps its paper's width
 * and can be scrolled sideways with a scrollbar in the window.
 *
 * @param {Number} widthMm the paper's width, as it is turned
 */
function expectSheetScrollsSideways(widthMm) {
    const sheet = document.querySelector(".o_dashboard_sheet");
    const box = sheet.closest(".o_dashboard_scroll");
    // At 96 pixels to the inch
    const paper = (widthMm / 25.4) * 96;
    const width = sheet.getBoundingClientRect().width;
    // Narrowed, its tables would wrap otherwise than they print
    if (Math.abs(width - paper) > 1) {
        throw new Error(`the sheet is ${width}px wide, not the ${paper}px of its paper`);
    }
    if (box.clientWidth >= paper) {
        throw new Error(
            `the sheet's box is ${box.clientWidth}px wide: as wide as the sheet, ` +
                "it leaves the window to cut it off"
        );
    }
    box.scrollLeft = paper;
    const scrolled = box.scrollLeft;
    box.scrollLeft = 0;
    if (!scrolled) {
        throw new Error("the sheet's box does not scroll sideways");
    }
    // A scrollbar at the foot of a sheet pages long is one nobody finds
    const bottom = box.getBoundingClientRect().bottom;
    if (bottom > window.innerHeight + 1) {
        throw new Error(
            `the sheet's box ends at ${bottom}px, below the window's ` +
                `${window.innerHeight}px: its scrollbar is out of sight`
        );
    }
}

/**
 * @returns {Object[]} steps from the home menu to the tours' dashboard
 */
function openLayoutTourDashboard() {
    return [
        {
            content: "Open the dashboards list",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Mystic Dashboards",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Dashboards submenu",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Open the tour dashboard",
            trigger: '.o_list_view .o_data_row:contains("Layout Tour Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
    ];
}

/**
 * @returns {Object[]} steps from the home menu into the tours' dashboard's
 *   layout editor, by the list's own button
 */
function editLayoutTourDashboard() {
    const steps = openLayoutTourDashboard();
    steps[steps.length - 1] = {
        content: "Edit the tour dashboard's layout from the list",
        trigger: '.o_list_view .o_data_row:contains("Layout Tour Dashboard") button[name="action_edit_layout"]',
        run: "click",
    };
    return steps;
}

registry.category("web_tour.tours").add("dashboard_layout_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        ...openLayoutTourDashboard(),
        {
            content: "The dashboard opens laid out as its widgets flowed: the chart, then the table beside it",
            trigger:
                ".o_dashboard_placement[data-x='0'][data-y='0'][data-w='6'][data-h='8'] ~ .o_dashboard_placement[data-x='6'][data-y='0'][data-w='6'][data-h='6']",
            async run() {
                // The actions' paths, not their ids, name the address; the
                // router pushes it a tick after the dashboard is on screen
                const deadline = Date.now() + 2000;
                while (!/\/odoo\/mystic-dashboards\/\d+\/mystic-dashboard$/.test(window.location.pathname)) {
                    if (Date.now() > deadline) {
                        throw new Error(`the dashboard's address is ${window.location.pathname}`);
                    }
                    await new Promise((resolve) => setTimeout(resolve, 50));
                }
            },
        },
        {
            content: "Switch to layout mode",
            trigger: ".o_dashboard_layout_toggle",
            run: "click",
        },
        {
            content: "Clear the grid",
            trigger: ".o_dashboard_layout_editing .o_dashboard_clear",
            run: "click",
        },
        {
            content: "Every widget waits in the palette",
            trigger: ".o_dashboard_canvas:not(:has(.o_dashboard_placement))",
        },
        {
            content: "Drag the first widget onto the top-left cell",
            trigger: ".o_dashboard_palette_item:first",
            async run(helpers) {
                await helpers.drag_and_drop("[data-cell-x='0'][data-cell-y='0']", {
                    position: {left: 10, top: 10},
                    relative: true,
                });
            },
        },
        {
            content: "It lands where it was dropped",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='0'][data-w='6'][data-h='8']",
        },
        {
            content: "Drag the second widget well below it, leaving a gap",
            trigger: ".o_dashboard_palette_item:first",
            async run(helpers) {
                await helpers.drag_and_drop("[data-cell-x='0'][data-cell-y='9']", {
                    position: {left: 10, top: 10},
                    relative: true,
                });
            },
        },
        {
            content: "The empty rows between them are kept",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='9'][data-h='6']",
        },
        {
            content: "Drag it onto the first widget",
            trigger: ".o_dashboard_placement[data-y='9']",
            run: "drag_and_drop [data-cell-x='0'][data-cell-y='0']",
        },
        {
            content: "It took the spot",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='0'][data-h='6']",
        },
        {
            content: "and pushed the widget that was there below it",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='6'][data-h='8']",
        },
        {
            content: "Send the pushed widget back to the palette",
            trigger: ".o_dashboard_placement[data-y='6'] .o_dashboard_unplace",
            run: "click",
        },
        {
            content: "It waits in the palette again, and in no layout at all it can be removed",
            trigger:
                ".o_dashboard_palette_item:contains('Partners by Country') .o_dashboard_remove_item",
        },
        {
            content: "Drop it from the palette onto the one on the grid",
            trigger: ".o_dashboard_palette_item:first",
            async run(helpers) {
                await helpers.drag_and_drop("[data-cell-x='0'][data-cell-y='0']", {
                    position: {left: 10, top: 10},
                    relative: true,
                });
            },
        },
        {
            content: "It lands where it was dropped",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='0'][data-h='8']",
        },
        {
            content: "and pushed the one that was there below, not under, it",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='8'][data-h='6']",
        },
        {
            content: "Clear the grid",
            trigger: ".o_dashboard_clear",
            run: "click",
        },
        {
            content: "Every widget waits in the palette again",
            trigger: ".o_dashboard_canvas:not(:has(.o_dashboard_placement))",
        },
        {
            content: "Add them all back",
            trigger: ".o_dashboard_place_all",
            run: "click",
        },
        {
            content: "They take the free spots in order, the chart first",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='0'][data-h='8']",
        },
        {
            content: "and the table beside it, taller",
            trigger: ".o_dashboard_placement[data-x='6'][data-y='0'][data-h='6']",
        },
        {
            content: "Leave layout mode",
            trigger: ".o_dashboard_layout_save",
            run: "click",
        },
        {
            content: "The dashboard is laid out now",
            trigger: ".o_mystic_dashboard_widgets:not(.o_dashboard_layout_editing)",
        },
    ],
});

registry.category("web_tour.tours").add("dashboard_layout_scroll_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        ...openLayoutTourDashboard(),
        {
            content: "The bottom widget is on the grid",
            trigger: ".o_dashboard_placement[data-y='35']",
        },
        {
            content: "and the whole grid can be scrolled to",
            trigger: ".o_mystic_dashboard_content",
            async run() {
                const content = document.querySelector(".o_mystic_dashboard_content");
                const last = document.querySelector(
                    ".o_dashboard_placement[data-y='35']"
                );
                const bottom =
                    last.getBoundingClientRect().bottom -
                    content.getBoundingClientRect().top +
                    content.scrollTop;
                if (content.scrollHeight + 1 < bottom) {
                    throw new Error(
                        `content stops at ${content.scrollHeight}px but the last ` +
                            `widget ends at ${Math.round(bottom)}px`
                    );
                }
                for (const placement of document.querySelectorAll(
                    ".o_dashboard_placement"
                )) {
                    const widget = placement.firstElementChild;
                    if (widget.offsetHeight > placement.clientHeight + 1) {
                        throw new Error(
                            `a widget is ${widget.offsetHeight}px tall in a ` +
                                `${placement.clientHeight}px cell`
                        );
                    }
                }
            },
        },
        {
            content: "A wheel over a widget scrolls the dashboard, not the widget",
            trigger: ".o_dashboard_placement",
            async run() {
                const content = document.querySelector(".o_mystic_dashboard_content");
                content.scrollTop = 0;
                document
                    .querySelector(".o_dashboard_placement .o_dashboard_widget")
                    .dispatchEvent(
                        new WheelEvent("wheel", {
                            deltaY: 240,
                            bubbles: true,
                            cancelable: true,
                        })
                    );
                if (content.scrollTop < 1) {
                    throw new Error(
                        "the wheel was swallowed by the widget under the pointer"
                    );
                }
            },
        },
        {
            content: "Open the editor on the tall dashboard",
            trigger: ".o_dashboard_layout_toggle",
            run: "click",
        },
        {
            content: "The panel stands within the window, Save at its foot, while the canvas scrolls",
            trigger: ".o_dashboard_layout_editing .o_dashboard_layout_save",
            async run() {
                const save = document.querySelector(".o_dashboard_layout_save");
                const bottom = save.getBoundingClientRect().bottom;
                if (bottom > window.innerHeight) {
                    throw new Error(
                        `Save ends at ${Math.round(bottom)}px in a ` +
                            `${window.innerHeight}px window`
                    );
                }
                const scroll = document.querySelector(".o_dashboard_scroll");
                if (scroll.scrollHeight <= scroll.clientHeight) {
                    throw new Error("the canvas does not scroll on its own");
                }
            },
        },
        {
            content: "Leave the editor",
            trigger: ".o_dashboard_layout_save",
            run: "click",
        },
        {
            content: "The dashboard is shown again",
            trigger: ".o_mystic_dashboard_widgets:not(.o_dashboard_layout_editing)",
        },
    ],
});

registry.category("web_tour.tours").add("dashboard_multi_widget_fit_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        ...openLayoutTourDashboard(),
        {
            content: "The multi-source widget is on the grid",
            trigger: ".o_dashboard_placement .o_dashboard_multi_widget",
        },
        {
            content: "and it fits the cell it was given",
            trigger: ".o_dashboard_placement .o_dashboard_multi_widget",
            async run() {
                const widget = document.querySelector(
                    ".o_dashboard_placement .o_dashboard_multi_widget"
                );
                const cell = widget.closest(".o_dashboard_placement");
                if (widget.offsetHeight > cell.clientHeight + 1) {
                    const content = widget.querySelector(".o_dashboard_widget_content");
                    const view = widget.querySelector(".o_dashboard_widget_chart");
                    throw new Error(
                        `widget=${widget.offsetHeight} cell=${cell.clientHeight} ` +
                            `content=${content.offsetHeight}/${content.scrollHeight} ` +
                            `view=${view?.offsetHeight}`
                    );
                }
            },
        },
    ],
});

/**
 * Wait until the table's box has grown past its stored two rows and the chart
 * has moved below it.
 *
 * @param {String} scope selector of the dashboard's widgets
 */
async function tableGrownAndChartPushed(scope) {
    const span = (element) => {
        const [start, end] = getComputedStyle(element).gridRow.split("/");
        const first = parseInt(start, 10);
        const last = end.includes("span") ? first + parseInt(end.replace("span", ""), 10) : parseInt(end, 10);
        return {first, last};
    };
    const deadline = Date.now() + 5000;
    for (;;) {
        const table = document.querySelector(`${scope} .o_dashboard_placement.o_fit_content`);
        const chart = document.querySelector(
            `${scope} .o_dashboard_placement:not(.o_fit_content):has(.o_dashboard_widget_chart)`
        );
        const rows = table && span(table);
        if (rows && rows.last - rows.first > 2 && span(chart).first >= rows.last) {
            const content = table.querySelector(":scope > .o_dashboard_widget");
            if (content.offsetHeight > table.clientHeight + 1) {
                throw new Error(`the table is ${content.offsetHeight}px in a ${table.clientHeight}px box`);
            }
            return;
        }
        if (Date.now() > deadline) {
            throw new Error(
                `table rows ${JSON.stringify(rows)}, chart rows ${JSON.stringify(chart && span(chart))}`
            );
        }
        await new Promise((resolve) => setTimeout(resolve, 50));
    }
}

/**
 * Drag a box by its top-left corner onto a cell's: a whole number of cells.
 *
 * @param {HTMLElement} box
 * @param {Number} x
 * @param {Number} y
 */
function dragBoxOnto(box, x, y) {
    const from = box.getBoundingClientRect();
    const to = document
        .querySelector(`[data-cell-x='${x}'][data-cell-y='${y}']`)
        .getBoundingClientRect();
    const at = (rect) => ({clientX: rect.left + 5, clientY: rect.top + 5, bubbles: true});
    box.dispatchEvent(new PointerEvent("pointerdown", {...at(from), button: 0}));
    window.dispatchEvent(new PointerEvent("pointermove", at(to)));
    window.dispatchEvent(new PointerEvent("pointerup", at(to)));
}

/**
 * @param {HTMLElement} box
 * @returns {Number} the first grid row a box shows on, from 0
 */
function shownRow(box) {
    return parseInt(getComputedStyle(box).gridRowStart, 10) - 1;
}

registry.category("web_tour.tours").add("dashboard_fit_content_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        ...openLayoutTourDashboard(),
        {
            content: "Enter layout mode",
            trigger: ".o_dashboard_layout_toggle",
            run: "click",
        },
        {
            content: "A chart cannot fit its content: it scales to its box",
            trigger:
                ".o_dashboard_layout_editing .o_dashboard_placement:has(.o_dashboard_widget_chart):not(:has(.o_dashboard_fit_content))",
        },
        {
            content: "Let the table grow with its rows",
            trigger: ".o_dashboard_layout_editing .o_dashboard_placement[data-y='0'] .o_dashboard_fit_content",
            run: "click",
        },
        {
            content: "The setting sticks to the table",
            trigger: ".o_dashboard_placement[data-y='0'] .o_dashboard_fit_content.o_active",
        },
        {
            content: "Its box takes its rows, and the chart under it moves down",
            trigger: ".o_dashboard_layout_editing .o_dashboard_placement.o_fit_content",
            run: () => tableGrownAndChartPushed(".o_dashboard_layout_editing"),
        },
        {
            content: "Move the chart beside the table",
            trigger: ".o_dashboard_placement:has(.o_dashboard_widget_chart)",
            run() {
                dragBoxOnto(
                    document.querySelector(".o_dashboard_placement:has(.o_dashboard_widget_chart)"),
                    6,
                    0
                );
            },
        },
        {
            content: "It stands beside it",
            trigger: ".o_dashboard_placement[data-x='6'][data-y='0']:has(.o_dashboard_widget_chart)",
        },
        {
            content: "Drag it back onto the first row under the table as it shows",
            trigger: ".o_dashboard_placement[data-x='6']:has(.o_dashboard_widget_chart)",
            run() {
                const table = document.querySelector(".o_dashboard_placement.o_fit_content");
                const below = shownRow(table) + parseInt(getComputedStyle(table).gridRowEnd.replace("span", ""), 10);
                dragBoxOnto(
                    document.querySelector(".o_dashboard_placement:has(.o_dashboard_widget_chart)"),
                    0,
                    below
                );
            },
        },
        {
            content: "It shows right there, stored right under the table's own two rows",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='2']:has(.o_dashboard_widget_chart)",
            run() {
                const table = document.querySelector(".o_dashboard_placement.o_fit_content");
                const chart = document.querySelector(
                    ".o_dashboard_placement:has(.o_dashboard_widget_chart)"
                );
                const tableBottom = table.getBoundingClientRect().bottom;
                const gap = parseFloat(getComputedStyle(table.parentElement).rowGap);
                const chartTop = chart.getBoundingClientRect().top;
                if (Math.abs(chartTop - tableBottom - gap) > 1) {
                    throw new Error(
                        `the chart shows ${chartTop - tableBottom}px under the table, ` +
                            `not one gap (${gap}px)`
                    );
                }
            },
        },
        {
            content: "Leave layout mode",
            trigger: ".o_dashboard_layout_save",
            run: "click",
        },
        {
            content: "Viewed, the table shows all its rows too",
            trigger:
                ".o_mystic_dashboard_widgets:not(.o_dashboard_layout_editing) .o_dashboard_placement.o_fit_content",
            run: () =>
                tableGrownAndChartPushed(".o_mystic_dashboard_widgets:not(.o_dashboard_layout_editing)"),
        },
    ],
});

registry.category("web_tour.tours").add("dashboard_print_layout_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        ...openLayoutTourDashboard(),
        {
            content: "Enter layout mode",
            trigger: ".o_dashboard_layout_toggle",
            run: "click",
        },
        {
            content: "Clear the screen layout, so the print one starts empty",
            trigger: ".o_dashboard_layout_editing .o_dashboard_clear",
            run: "click",
        },
        {
            content: "Switch to the print layout",
            trigger: ".o_dashboard_layout_kind_print",
            run: "click",
        },
        {
            content: "Its pages are marked on the canvas",
            trigger: ".o_dashboard_page_break[data-page='1']",
        },
        {
            content: "Put a widget on the sheet",
            trigger: ".o_dashboard_palette_item",
            run: "click",
        },
        {
            content: "Tell it to stay whole on the printed page",
            trigger: ".o_dashboard_placement .o_dashboard_page_rule_keep",
            run: "click",
        },
        {
            content: "The rule sticks to that widget",
            trigger: ".o_dashboard_placement .o_dashboard_page_rule_keep.o_active",
        },
        {
            content: "Open the widget's form from the sheet",
            trigger: ".o_dashboard_placement .o_dashboard_edit_widget",
            run: "click",
        },
        {
            content: "The form opens in a dialog",
            trigger: ".modal .o_form_view",
        },
        {
            content: "Close it without changes",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "The sheet is still being edited, the widget still on it",
            trigger:
                "body:not(.modal-open) .o_dashboard_layout_editing .o_dashboard_sheet .o_dashboard_placement",
        },
        {
            content: "and the canvas is a sheet, as wide as the paper is",
            trigger: ".o_dashboard_canvas.o_dashboard_sheet",
            async run() {
                const sheet = document.querySelector(".o_dashboard_sheet");
                // A sheet takes the width its paper asks for; stretching to
                // fill the window is what it must not do
                const available = sheet.parentElement.clientWidth;
                if (sheet.clientWidth >= available - 20) {
                    throw new Error(
                        `the sheet filled its ${available}px container instead of ` +
                            "taking the width of a page"
                    );
                }
                // And as tall as its rows, a whole page at least
                if (sheet.scrollHeight > sheet.clientHeight + 1) {
                    throw new Error(
                        `the sheet is ${sheet.clientHeight}px tall but its rows ` +
                            `run on to ${sheet.scrollHeight}px`
                    );
                }
            },
        },
        {
            content: "and the sheet is measured in paper, not in screen",
            trigger: ".o_dashboard_canvas.o_mystic_paper",
            async run() {
                const canvas = document.querySelector(".o_dashboard_canvas");
                const rows = parseFloat(getComputedStyle(canvas).gridAutoRows);
                // On A4 portrait a row is 10mm of paper, 37.8px at 96dpi
                if (Math.abs(rows - 37.8) > 1) {
                    throw new Error(`a row of the sheet is ${rows}px, not 10mm`);
                }
            },
        },
        {
            content: "A4 portrait holds 21 rows",
            trigger: ".o_dashboard_paper:contains('21 rows to a page')",
        },
        {
            content: "Turn the paper",
            trigger: ".o_dashboard_paper_orientation",
            run: "select landscape",
        },
        {
            content: "Landscape holds fewer",
            trigger: ".o_dashboard_paper:contains('14 rows to a page')",
        },
        {
            content: "With two layouts, open the dashboard on the print one",
            trigger: ".o_dashboard_opening_layout select",
            run: "select print",
        },
        {
            content: "Take A2, which in landscape is wider than the window",
            trigger: ".o_dashboard_paper_size",
            run: "select a2",
        },
        {
            content: "The sheet keeps the paper's width and scrolls sideways",
            trigger: ".o_dashboard_paper:contains('30 rows to a page')",
            async run() {
                expectSheetScrollsSideways(594);
            },
        },
        {
            content: "Back to the screen layout",
            trigger: ".o_dashboard_layout_kind_screen",
            run: "click",
        },
        {
            content: "which has no pages",
            trigger: ".o_dashboard_canvas:not(:has(.o_dashboard_page_break))",
        },
        {
            content: "The palette marks the widget as placed on paper, so it cannot be removed",
            trigger:
                ".o_dashboard_palette_item:has(.o_dashboard_palette_placed:contains('Print')):not(:has(.o_dashboard_remove_item))",
        },
        {
            content: "Edit the print layout again",
            trigger: ".o_dashboard_layout_kind_print",
            run: "click",
        },
        {
            content: "It still places the widget",
            trigger: ".o_dashboard_sheet .o_dashboard_placement",
        },
        {
            content: "Leave layout mode from the print layout",
            trigger: ".o_dashboard_layout_save",
            run: "click",
        },
        {
            content: "The dashboard shows its screen layout, which places nothing",
            trigger:
                ".o_mystic_dashboard_widgets:not(.o_dashboard_layout_editing) .o_dashboard_canvas:not(:has(.o_dashboard_placement))",
        },
        {
            content: "Show the print layout",
            trigger: ".o_dashboard_show_print",
            run: "click",
        },
        {
            content: "Its A2 sheet scrolls sideways in the window, as in the editor",
            trigger: ".o_mystic_dashboard_widgets:not(.o_dashboard_layout_editing) .o_dashboard_sheet",
            async run() {
                expectSheetScrollsSideways(594);
            },
        },
    ],
});

registry.category("web_tour.tours").add("dashboard_layout_remove_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        ...editLayoutTourDashboard(),
        {
            content: "Clear the grid",
            trigger: ".o_dashboard_layout_editing .o_dashboard_clear",
            run: "click",
        },
        {
            content: "Remove the table, which no layout places",
            trigger: ".o_dashboard_palette_item:contains('Partner List') .o_dashboard_remove_item",
            run: "click",
        },
        {
            content: "Confirm",
            trigger: ".modal .btn-primary:contains('Remove')",
            run: "click",
        },
        {
            content: "It is gone from the palette, the other widget still waits",
            trigger:
                "body:not(.modal-open) .o_dashboard_palette:not(:has(.o_dashboard_palette_item:contains('Partner List'))) .o_dashboard_palette_item:contains('Partners by Country')",
        },
        {
            content: "Duplicate the one left from the palette",
            trigger: ".o_dashboard_palette_item:contains('Partners by Country') .o_dashboard_duplicate_item",
            run: "click",
        },
        {
            content: "The copy waits beside it",
            trigger: ".o_dashboard_palette_item:contains('Partners by Country copy')",
        },
        {
            content: "Open the copy's form from the palette",
            trigger: ".o_dashboard_palette_item:contains('Partners by Country copy') .o_dashboard_edit_widget",
            run: "click",
        },
        {
            content: "The form opens in a dialog",
            trigger: ".modal .o_form_view",
        },
        {
            content: "Close it",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "Widen the panel by dragging its edge onto the canvas",
            trigger: ".o_dashboard_palette_resizer",
            async run(helpers) {
                await helpers.drag_and_drop(".o_dashboard_canvas");
            },
        },
        {
            content: "The panel is wider than its 16rem default, and remembers it",
            trigger: ".o_dashboard_palette",
            run() {
                const width = this.anchor.getBoundingClientRect().width;
                if (width <= 300) {
                    throw new Error(`The panel is ${width}px wide`);
                }
                if (!localStorage.getItem("mystic_dashboard_palette_width")) {
                    throw new Error("The panel width was not stored");
                }
            },
        },
        {
            content: "Leave layout mode",
            trigger: ".o_dashboard_layout_save",
            run: "click",
        },
        {
            content: "The dashboard is shown again",
            trigger: ".o_mystic_dashboard_widgets:not(.o_dashboard_layout_editing)",
        },
    ],
});
