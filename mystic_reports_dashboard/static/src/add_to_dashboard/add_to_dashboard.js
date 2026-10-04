/** @odoo-module **/

import {Component, onWillStart, useState} from "@odoo/owl";
import {Dialog} from "@web/core/dialog/dialog";
import {DropdownItem} from "@web/core/dropdown/dropdown_item";
import {_t} from "@web/core/l10n/translation";
import {registry} from "@web/core/registry";
import {useService} from "@web/core/utils/hooks";
import {user} from "@web/core/user";

/**
 * Why the view's state cannot become a widget, or null when it can. The
 * server refuses the same states; this disables the entry before the click.
 *
 * @param {String} viewType "pivot" or "graph"
 * @param {Object} context the view's favorite context
 * @returns {String|null}
 */
export function unsupportedReason(viewType, context) {
    if (viewType === "graph") {
        const groupBys = context.graph_groupbys || [];
        if (!groupBys.length) {
            return _t("Group the graph by a field first: that is the chart's axis.");
        }
        if (groupBys.length > 2) {
            return _t("A chart has an axis and one series: group by two fields at most.");
        }
        if (groupBys.length === 2 && groupBys[1].includes(":")) {
            return _t("A chart's series cannot be grouped by a date interval.");
        }
        return null;
    }
    if (!(context.pivot_row_groupby || []).length) {
        return _t("Group the pivot's rows by a field first.");
    }
    if ((context.pivot_column_groupby || []).length > 1) {
        return _t("A pivot table has one column field: group the columns by one field.");
    }
    return null;
}

/**
 * Asks for the dashboard, makes the widget of the view the dialog was opened
 * from, and opens the widget's form to adjust it.
 */
export class AddToDashboardDialog extends Component {
    static template = "mystic_reports_dashboard.AddToDashboardDialog";
    static components = {Dialog};
    static props = {
        close: Function,
        name: String,
        view: Object,
    };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            dashboards: [],
            dashboardId: null,
            saving: false,
        });

        onWillStart(async () => {
            const dashboards = await this.orm.searchRead(
                "mystic.dashboard",
                [],
                ["name", "can_edit"]
            );
            this.state.dashboards = dashboards.filter((dashboard) => dashboard.can_edit);
            this.state.dashboardId = this.state.dashboards[0]?.id || null;
        });
    }

    async add() {
        if (!this.state.dashboardId || this.state.saving) {
            return;
        }
        this.state.saving = true;
        let formAction = null;
        try {
            formAction = await this.orm.call("mystic.dashboard.widget", "create_from_view", [], {
                dashboard_id: this.state.dashboardId,
                name: this.props.name,
                ...this.props.view,
            });
        } finally {
            this.state.saving = false;
        }
        this.props.close();
        await this.action.doAction(formAction);
    }
}

/**
 * Cog-menu entry of pivot and graph views, for dashboard managers: *Add to
 * Mystic dashboard*.
 *
 * The view's state is what it puts in a favorite — the pivot's measures and
 * group-bys, the graph's mode, measure and group-bys — read through the
 * search model as *Save current search* does. The records are the view's
 * domain; an active date filter is passed by its field so the widget can
 * follow the dashboard period on it instead of the dates the filter froze.
 */
export class AddToDashboard extends Component {
    static template = "mystic_reports_dashboard.AddToDashboard";
    static components = {DropdownItem};
    static props = {};

    setup() {
        this.dialog = useService("dialog");
        // The dropdown renders its content when opened, so this is current
        const {context} = this.env.searchModel.getPreFavoriteValues();
        this.context = context;
        this.reason = unsupportedReason(this.env.config.viewType, context);
    }

    open() {
        if (this.reason) {
            return;
        }
        const searchModel = this.env.searchModel;
        const dateFilter = searchModel
            .getSearchItems((item) => item.type === "dateFilter" && item.isActive)
            .at(0);
        this.dialog.add(AddToDashboardDialog, {
            name: this.env.config.getDisplayName(),
            view: {
                model: searchModel.resModel,
                view_type: this.env.config.viewType,
                domain: searchModel.domain,
                // Not `context`: over RPC that name is the environment's
                view_context: this.context,
                date_field: dateFilter ? dateFilter.fieldName : null,
            },
        });
    }
}

registry.category("cogMenu").add(
    "mystic-add-to-dashboard",
    {
        Component: AddToDashboard,
        groupNumber: 20,
        isDisplayed: async ({config}) =>
            config.actionType === "ir.actions.act_window" &&
            ["pivot", "graph"].includes(config.viewType) &&
            (await user.hasGroup("mystic_reports_dashboard.group_mystic_dashboard_manager")),
    },
    {sequence: 20}
);
