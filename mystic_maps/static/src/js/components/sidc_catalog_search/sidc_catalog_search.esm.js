/** @odoo-module */

import { Component, useState } from "@odoo/owl";

/**
 * Autocomplete search for the SIDC catalog.
 * Debounces input by 300ms, fetches leaf nodes from mystic.map.sidc.catalog,
 * and fires onSelect with the chosen record's SIDC components.
 *
 * Props:
 *   configService {ConfigService}
 *   onSelect      {Function}  — callback({id, name, sidc, symbolSetCode, entityCode})
 */
export class SidcCatalogSearch extends Component {
    static template = "mystic_maps.SidcCatalogSearch";
    static props = {
        configService: Object,
        onSelect: Function,
    };

    setup() {
        this.state = useState({
            query: "",
            results: [],
            loading: false,
            open: false,
        });
        this._debounceTimer = null;
    }

    /**
     * Handle search input with debounce.
     * @param {Event} ev - input event
     */
    onInput(ev) {
        this.state.query = ev.target.value;
        clearTimeout(this._debounceTimer);

        if (this.state.query.length < 2) {
            this.state.results = [];
            this.state.open = false;
            return;
        }

        this._debounceTimer = setTimeout(() => this.doSearch(), 300);
    }

    /**
     * Perform the catalog search.
     */
    async doSearch() {
        this.state.loading = true;
        try {
            const hits = await this.props.configService.searchSidcCatalog(
                this.state.query
            );
            // Name_search returns [[id, displayName], ...]
            this.state.results = hits.map(([id, displayName]) => ({
                id,
                displayName,
            }));
            this.state.open = this.state.results.length > 0;
        } catch (e) {
            this.state.results = [];
            this.state.open = false;
        }
        this.state.loading = false;
    }

    /**
     * Select a catalog entry and read its SIDC fields.
     * @param {Object} hit - {id, displayName}
     */
    async selectItem(hit) {
        // Read full record to get sidc components
        const [rec] = await this.props.configService.orm.read(
            "mystic.map.sidc.catalog",
            [hit.id],
            ["name", "sidc", "symbol_set_code", "entity_code"]
        );

        this.state.query = hit.displayName;
        this.state.open = false;
        this.state.results = [];

        this.props.onSelect({
            id: rec.id,
            name: rec.name,
            sidc: rec.sidc,
            symbolSetCode: rec.symbol_set_code,
            entityCode: rec.entity_code,
        });
    }

    /**
     * Close dropdown on blur (with small delay so click can register).
     */
    onBlur() {
        setTimeout(() => {
            this.state.open = false;
        }, 200);
    }

    /**
     * Re-open dropdown on focus if results exist.
     */
    onFocus() {
        if (this.state.results.length > 0) {
            this.state.open = true;
        }
    }
}
