/** @odoo-module */

import { sandboxConfigStore } from "../stores/sandbox_config_store.esm";

/**
 * Service wrapping all ORM calls for map configuration management.
 * After every write, re-reads config_json from the server and pushes
 * the parsed result into sandboxConfigStore.
 */
export class ConfigService {
    /**
     * @param {Object} orm - ORM service instance
     */
    constructor(orm) {
        this.orm = orm;
    }

    // ── Config ──────────────────────────────────────────────

    /**
     * List all active map configurations.
     * @returns {Promise<Array>} configs with id and name
     */
    async listConfigs() {
        return this.orm.searchRead(
            "mystic.map.config",
            [["active", "=", true]],
            ["id", "name"],
            { order: "sequence, name" }
        );
    }

    /**
     * Load a config by ID and push to store.
     * If no ID, loads the first active config.
     * @param {Number|null} configId - config record ID
     * @returns {Promise<Object|null>} parsed config or null
     */
    async loadConfig(configId) {
        let config = null;
        let resolvedId = configId;

        if (configId) {
            const [data] = await this.orm.read(
                "mystic.map.config",
                [configId],
                ["config_json"]
            );
            config = JSON.parse(data.config_json);
        } else {
            const configs = await this.orm.searchRead(
                "mystic.map.config",
                [["active", "=", true]],
                ["config_json"],
                { limit: 1, order: "sequence" }
            );
            if (configs.length > 0) {
                config = JSON.parse(configs[0].config_json);
                resolvedId = configs[0].id;
            }
        }

        if (config) {
            sandboxConfigStore.setConfig(config);
        }
        return { config, configId: resolvedId };
    }

    /**
     * Re-read config_json from server and push to store.
     * @param {Number} configId - config record ID
     */
    async reloadConfig(configId) {
        const [data] = await this.orm.read(
            "mystic.map.config",
            [configId],
            ["config_json"]
        );
        const config = JSON.parse(data.config_json);
        sandboxConfigStore.setConfig(config);
    }

    // ── Layers ──────────────────────────────────────────────

    /**
     * Create a new layer record.
     * @param {Number} configId - parent config ID
     * @param {Object} vals - layer field values
     * @returns {Promise<Number>} created record ID
     */
    async createLayer(configId, vals) {
        const id = await this.orm.create("mystic.map.config.layer", [
            { ...vals, config_id: configId },
        ]);
        await this.reloadConfig(configId);
        return id;
    }

    /**
     * Update a layer record.
     * @param {Number} id - layer record ID
     * @param {Object} vals - field values to write
     * @param {Number} configId - parent config ID
     */
    async writeLayer(id, vals, configId) {
        await this.orm.write("mystic.map.config.layer", [id], vals);
        await this.reloadConfig(configId);
    }

    /**
     * Delete a layer record.
     * @param {Number} id - layer record ID
     * @param {Number} configId - parent config ID
     */
    async unlinkLayer(id, configId) {
        await this.orm.unlink("mystic.map.config.layer", [id]);
        await this.reloadConfig(configId);
    }

    // ── Icon Mappings ───────────────────────────────────────

    /**
     * Create a new icon mapping record.
     * @param {Number} configId - parent config ID
     * @param {Object} vals - icon mapping field values
     * @returns {Promise<Number>} created record ID
     */
    async createIconMapping(configId, vals) {
        const id = await this.orm.create("mystic.map.icon.mapping", [
            { ...vals, config_id: configId },
        ]);
        await this.reloadConfig(configId);
        return id;
    }

    /**
     * Update an icon mapping record.
     * @param {Number} id - icon mapping record ID
     * @param {Object} vals - field values to write
     * @param {Number} configId - parent config ID
     */
    async writeIconMapping(id, vals, configId) {
        await this.orm.write("mystic.map.icon.mapping", [id], vals);
        await this.reloadConfig(configId);
    }

    /**
     * Delete an icon mapping record.
     * @param {Number} id - icon mapping record ID
     * @param {Number} configId - parent config ID
     */
    async unlinkIconMapping(id, configId) {
        await this.orm.unlink("mystic.map.icon.mapping", [id]);
        await this.reloadConfig(configId);
    }

    /**
     * Populate icon mappings from category model records.
     * @param {Number} configId - config record ID
     */
    async populateIconMappings(configId) {
        await this.orm.call(
            "mystic.map.config",
            "action_populate_icon_mappings",
            [configId]
        );
        await this.reloadConfig(configId);
    }

    // ── Polygon Styles ──────────────────────────────────────

    /**
     * Create a new polygon style record.
     * @param {Number} configId - parent config ID
     * @param {Object} vals - polygon style field values
     * @returns {Promise<Number>} created record ID
     */
    async createPolygonStyle(configId, vals) {
        const id = await this.orm.create("mystic.map.polygon.style", [
            { ...vals, config_id: configId },
        ]);
        await this.reloadConfig(configId);
        return id;
    }

    /**
     * Update a polygon style record.
     * @param {Number} id - polygon style record ID
     * @param {Object} vals - field values to write
     * @param {Number} configId - parent config ID
     */
    async writePolygonStyle(id, vals, configId) {
        await this.orm.write("mystic.map.polygon.style", [id], vals);
        await this.reloadConfig(configId);
    }

    /**
     * Delete a polygon style record.
     * @param {Number} id - polygon style record ID
     * @param {Number} configId - parent config ID
     */
    async unlinkPolygonStyle(id, configId) {
        await this.orm.unlink("mystic.map.polygon.style", [id]);
        await this.reloadConfig(configId);
    }

    // ── SIDC Catalog ────────────────────────────────────────

    /**
     * Search SIDC catalog by name.
     * @param {String} query - search term
     * @param {Number} limit - max results
     * @returns {Promise<Array>} matching catalog records
     */
    async searchSidcCatalog(query, limit = 20) {
        if (!query || query.length < 2) {
            return [];
        }
        return this.orm.call(
            "mystic.map.sidc.catalog",
            "name_search",
            [],
            {
                name: query,
                args: [["child_ids", "=", false]],
                limit: limit,
            }
        );
    }
}
