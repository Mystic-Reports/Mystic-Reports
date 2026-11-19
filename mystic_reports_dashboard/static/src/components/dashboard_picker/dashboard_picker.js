/** @odoo-module **/

/**
 * The dashboards whose content the user may change, for the
 * `mystic_reports_dashboard.DashboardPicker` template to list.
 *
 * @param {Object} orm
 * @param {Number} [excludeId] a dashboard to leave out
 * @returns {Promise<Object[]>} records with their `id` and `name`
 */
export async function editableDashboards(orm, excludeId = null) {
    const dashboards = await orm.searchRead("mystic.dashboard", [], ["name", "can_edit"]);
    return dashboards.filter((dashboard) => dashboard.can_edit && dashboard.id !== excludeId);
}
