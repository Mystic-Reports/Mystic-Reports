/** @odoo-module */

import { Component, onWillStart, reactive, useState } from "@odoo/owl";

import { sandboxConfigStore } from "../../stores/sandbox_config_store.esm";
import { useService } from "@web/core/utils/hooks";

const STROKE_DASH_OPTIONS = [
    { value: "solid", label: "Solid" },
    { value: "dashed", label: "Dashed" },
    { value: "dotted", label: "Dotted" },
];

/**
 * Polygon style tab component.
 * Persists via ConfigService ORM calls.
 *
 * Props:
 *   configService {ConfigService}
 *   configId      {Number}
 */
export class PolygonPicker extends Component {
    static template = "mystic_maps.PolygonPicker";
    static props = {
        configService: Object,
        configId: Number,
    };

    setup() {
        this.orm = useService("orm");
        this.configStore = reactive(sandboxConfigStore, () => this.render());

        this.state = useState({
            editingStyle: null,
            categories: [],
            categoryModel: null,
            saving: false,
        });

        this.strokeDashOptions = STROKE_DASH_OPTIONS;

        onWillStart(async () => {
            this.state.categoryModel =
                this.configStore.config?.categoryModel || null;
            await this.loadCategories();
        });
    }

    /**
     * Get polygon styles from store.
     * @returns {Array}
     */
    get polygonStyles() {
        return this.configStore.config?.polygonStyles || [];
    }

    /**
     * Get available icon mappings for overlay dropdown.
     * @returns {Array}
     */
    get iconMappings() {
        return this.configStore.config?.iconMappings || [];
    }

    /**
     * Check if category selection is available.
     * @returns {Boolean}
     */
    get hasCategoryModel() {
        return Boolean(this.state.categoryModel);
    }

    /**
     * Start editing a style.
     * @param {Object} style - The style to edit
     */
    editStyle(style) {
        this.state.editingStyle = { ...style };
    }

    /**
     * Start creating a new style.
     */
    newStyle() {
        this.state.editingStyle = {
            id: null,
            name: "",
            categoryId: null,
            categoryName: null,
            fillColor: "#3388ff",
            fillOpacity: 0.3,
            strokeColor: "#333333",
            strokeWidth: 2,
            strokeDash: "solid",
            iconMappingId: null,
            iconMappingSidc: null,
        };
    }

    /**
     * Cancel editing.
     */
    cancelEdit() {
        this.state.editingStyle = null;
    }

    /**
     * Save the current style via ORM.
     */
    async saveStyle() {
        const style = this.state.editingStyle;
        if (!style || this.state.saving) {
            return;
        }

        this.state.saving = true;
        try {
            const vals = {
                name: style.name || null,
                category_id: style.categoryId || false,
                fill_color: style.fillColor,
                fill_opacity: style.fillOpacity,
                stroke_color: style.strokeColor,
                stroke_width: style.strokeWidth,
                stroke_dash: style.strokeDash,
                icon_mapping_id: style.iconMappingId || false,
            };

            if (style.id) {
                await this.props.configService.writePolygonStyle(
                    style.id,
                    vals,
                    this.props.configId
                );
            } else {
                await this.props.configService.createPolygonStyle(
                    this.props.configId,
                    vals
                );
            }
            this.state.editingStyle = null;
        } finally {
            this.state.saving = false;
        }
    }

    /**
     * Delete a style via ORM.
     * @param {Number} styleId - ID of the style to delete
     */
    async deleteStyle(styleId) {
        await this.props.configService.unlinkPolygonStyle(
            styleId,
            this.props.configId
        );
    }

    /**
     * Handle fill color change.
     * @param {Event} ev - Input event
     */
    onFillColorChange(ev) {
        if (this.state.editingStyle) {
            this.state.editingStyle.fillColor = ev.target.value;
        }
    }

    /**
     * Handle fill opacity change.
     * @param {Event} ev - Input event
     */
    onFillOpacityChange(ev) {
        if (this.state.editingStyle) {
            this.state.editingStyle.fillOpacity = parseFloat(ev.target.value);
        }
    }

    /**
     * Handle stroke color change.
     * @param {Event} ev - Input event
     */
    onStrokeColorChange(ev) {
        if (this.state.editingStyle) {
            this.state.editingStyle.strokeColor = ev.target.value;
        }
    }

    /**
     * Handle stroke width change.
     * @param {Event} ev - Input event
     */
    onStrokeWidthChange(ev) {
        if (this.state.editingStyle) {
            this.state.editingStyle.strokeWidth = parseFloat(ev.target.value);
        }
    }

    /**
     * Handle stroke dash change.
     * @param {Event} ev - Change event
     */
    onStrokeDashChange(ev) {
        if (this.state.editingStyle) {
            this.state.editingStyle.strokeDash = ev.target.value;
        }
    }

    /**
     * Handle name change.
     * @param {Event} ev - Input event
     */
    onNameChange(ev) {
        if (this.state.editingStyle) {
            this.state.editingStyle.name = ev.target.value;
        }
    }

    /**
     * Handle icon mapping overlay change.
     * @param {Event} ev - Change event
     */
    onIconMappingChange(ev) {
        if (!this.state.editingStyle) {
            return;
        }
        const id = ev.target.value ? parseInt(ev.target.value, 10) : null;
        const mapping = this.iconMappings.find((m) => m.id === id);
        this.state.editingStyle.iconMappingId = id;
        this.state.editingStyle.iconMappingSidc = mapping?.sidc || null;
    }

    /**
     * Handle category selection change.
     * @param {Event} ev - Change event
     */
    onCategoryChange(ev) {
        if (!this.state.editingStyle) {
            return;
        }
        const id = ev.target.value ? parseInt(ev.target.value, 10) : null;
        const selected = this.state.categories.find((c) => c.id === id);
        this.state.editingStyle.categoryId = id;
        this.state.editingStyle.categoryName = selected?.name || null;
        if (!this.state.editingStyle.name && selected) {
            this.state.editingStyle.name = selected.name;
        }
    }

    /**
     * Get CSS preview style for a polygon style.
     * @param {Object} style - Polygon style object
     * @returns {String} CSS style string
     */
    getPreviewCss(style) {
        const fill = style.fillColor || "#3388ff";
        const opacity =
            style.fillOpacity === null ? 0.3 : style.fillOpacity;
        const stroke = style.strokeColor || "#333333";
        const width = style.strokeWidth || 2;
        let borderStyle = "solid";
        if (style.strokeDash === "dashed") {
            borderStyle = "dashed";
        } else if (style.strokeDash === "dotted") {
            borderStyle = "dotted";
        }
        return (
            `background-color: ${fill}; opacity: ${opacity}; ` +
            `border: ${width}px ${borderStyle} ${stroke};`
        );
    }

    /**
     * Load available categories from the configured model.
     */
    async loadCategories() {
        const model = this.state.categoryModel;
        if (!model) {
            this.state.categories = [];
            return;
        }

        try {
            let domain = [];
            try {
                const fields = await this.orm.call(model, "fields_get", [
                    ["active"],
                ]);
                if (fields.active) {
                    domain = [["active", "=", true]];
                }
            } catch (e) {
                // Model might not have active field
            }

            const records = await this.orm.searchRead(
                model,
                domain,
                ["id", "name"],
                { order: "name", limit: 500 }
            );
            this.state.categories = records;
        } catch (e) {
            console.warn(`Could not load categories from ${model}:`, e);
            this.state.categories = [];
        }
    }
}
