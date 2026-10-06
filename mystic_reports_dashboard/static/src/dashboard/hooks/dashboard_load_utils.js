/** @odoo-module **/

/**
 * Detect whether this load is a silent auto-refresh (only refreshKey changed)
 * vs a filter/period change that should show the loading skeleton.
 *
 * @param {Object|null} prevConfig
 * @param {Object|null} config
 * @returns {Boolean}
 */
export function isSilentAutoRefresh(prevConfig, config) {
    if (!prevConfig || !config) {
        return false;
    }
    const filtersChanged =
        prevConfig.period !== config.period ||
        prevConfig.periodId !== config.periodId ||
        prevConfig.customStart !== config.customStart ||
        prevConfig.customEnd !== config.customEnd ||
        prevConfig.filterType !== config.filterType;
    return !filtersChanged && prevConfig.refreshKey !== config.refreshKey;
}

/**
 * @param {Object|null} config
 * @returns {Object}
 */
export function snapshotDashboardConfig(config) {
    return {
        period: config?.period,
        periodId: config?.periodId,
        customStart: config?.customStart,
        customEnd: config?.customEnd,
        filterType: config?.filterType,
        refreshKey: config?.refreshKey,
    };
}
