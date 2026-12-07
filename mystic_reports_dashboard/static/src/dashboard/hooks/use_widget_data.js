/** @odoo-module **/

import {onWillUnmount, onWillUpdateProps, useComponent, useEffect, useState} from "@odoo/owl";
import {requestPeriod, widgetKey} from "../widget_context";
import {widgetKinds} from "../widget_kinds";

/**
 * A widget's data: those it comes with (its `_data`), else read of its
 * model for its widget context's period, and again when the widget context
 * asks (see `WidgetContext`) or the widget is changed. For a component given
 * the `widget` and its `widgetContext` as props.
 *
 * @returns {Object} reactive `{data, loading, error}`
 */
export function useWidgetData() {
    const component = useComponent();
    // Not `useService`: its calls never answer once the component is gone,
    // and a load must always be counted as over
    const orm = component.env.services.orm;
    const state = useState({
        data: null,
        loading: true,
        error: null,
    });

    // Track request cancellation to prevent stale updates
    let currentRequestId = 0;
    let shown = null;

    function askModel(widget, widgetContext) {
        // A kind no module registered is drawn as a data widget, which
        // another kind's data would break
        if (!widgetKinds.contains(widget._kind)) {
            return {error: "Unknown widget kind"};
        }
        return orm.call(widget._model, "dashboard_data", [[widget.id]], {
            period: requestPeriod(widgetContext),
        });
    }

    // An answer, which is the data or why there is none
    function show(data) {
        state.error = data.error || null;
        state.data = data.error ? null : data;
    }

    async function loadData({silent = false} = {}) {
        const {widget, widgetContext} = component.props;
        // A widget that comes with its data, as a print's: nothing to ask
        if (widget._data !== undefined) {
            show(widget._data);
            state.loading = false;
            return;
        }
        const requestId = ++currentRequestId;
        const loaderKey = widgetKey(widget);
        widgetContext.loadStarted?.(loaderKey);

        // Show skeleton on initial load and period/filter changes;
        // keep existing data visible during auto-refresh.
        if (!silent || state.data === null) {
            state.loading = true;
        }
        state.error = null;

        try {
            const data = await askModel(widget, widgetContext);

            // Only update if this is still the latest request
            if (requestId !== currentRequestId) {
                return;
            }
            show(data);
        } catch (error) {
            // Only update if this is still the latest request
            if (requestId !== currentRequestId) {
                return;
            }
            state.error = `Failed to load data: ${error.message}`;
            state.data = null;
        } finally {
            // Only update if this is still the latest request
            if (requestId === currentRequestId) {
                state.loading = false;
            }
            widgetContext.loadEnded?.(loaderKey);
        }
    }

    // The data on screen were read for the widget as it was last saved. Saved
    // since (edited here, or elsewhere and read again by a refresh), it may
    // be drawn by another view, which those data would break: a table's
    // drawn as a chart. So they go before the widget is drawn again, which
    // an effect would be too late for.
    onWillUpdateProps((nextProps) => {
        if (nextProps.widget.write_date !== component.props.widget.write_date) {
            state.data = null;
            state.error = null;
            state.loading = true;
        }
    });

    // Load data on mount, and again when the widget context's period or
    // refresh key changes, or the widget is saved
    useEffect(
        (period) => {
            // A refresh of the same period keeps the figures on screen; a
            // new period shows the skeleton, as does a widget saved since,
            // whose data are gone
            const silent = shown !== null && shown === period;
            shown = period;
            loadData({silent});
        },
        () => [
            JSON.stringify(component.props.widgetContext.period ?? null),
            component.props.widgetContext.refreshKey,
            component.props.widget.write_date,
        ]
    );

    // Cancel in-flight requests when component unmounts:
    // bumping the id invalidates any pending response
    onWillUnmount(() => {
        currentRequestId++;
    });

    return state;
}
