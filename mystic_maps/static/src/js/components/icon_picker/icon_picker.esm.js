/** @odoo-module */

import { Component, onWillStart, reactive, useState } from "@odoo/owl";

import { useService } from "@web/core/utils/hooks";

import { MilsymbolHelper } from "../../utils/milsymbol_helper.esm";
import { SidcCatalogSearch } from "../sidc_catalog_search/sidc_catalog_search.esm";
import { sandboxConfigStore } from "../../stores/sandbox_config_store.esm";

// SIDC options for the UI - 2-digit codes per MIL-STD-2525D
const SIDC_IDENTITY_OPTIONS = [
    { value: "00", label: "Pending", color: "#FFFF80" },
    { value: "01", label: "Unknown", color: "#FFFF80" },
    { value: "02", label: "Assumed Friend", color: "#80E0FF" },
    { value: "03", label: "Friend", color: "#80E0FF" },
    { value: "04", label: "Neutral", color: "#AAFFAA" },
    { value: "05", label: "Suspect", color: "#FF8080" },
    { value: "06", label: "Hostile", color: "#FF8080" },
];

const SIDC_SYMBOL_SET_OPTIONS = [
    { value: "01", label: "Air" },
    { value: "05", label: "Air Missile" },
    { value: "10", label: "Land Unit" },
    { value: "15", label: "Land Equipment" },
    { value: "20", label: "Land Installation" },
    { value: "25", label: "Land Installation (Control)" },
    { value: "30", label: "Sea Surface" },
    { value: "35", label: "Sea Subsurface" },
    { value: "40", label: "Activities" },
];

// Common entity presets from MIL-STD-2525D — quick-select shortcuts
const ENTITY_PRESETS = [
    { code: "121100", label: "Ground Unit", symbolSet: "10" },
    { code: "130100", label: "Air Defence", symbolSet: "10" },
    { code: "130300", label: "Field Gun", symbolSet: "10" },
    { code: "110700", label: "Signal/Antenna", symbolSet: "10" },
    { code: "120200", label: "Tracked Vehicle", symbolSet: "15" },
    { code: "120100", label: "Armoured Vehicle", symbolSet: "15" },
    { code: "140100", label: "Wheeled Vehicle", symbolSet: "15" },
    { code: "111600", label: "Rocket Launcher", symbolSet: "15" },
    { code: "130100", label: "Bridge", symbolSet: "15" },
    { code: "210100", label: "Mine", symbolSet: "15" },
    { code: "110400", label: "UAV", symbolSet: "01" },
    { code: "110100", label: "Fixed Wing", symbolSet: "01" },
    { code: "110200", label: "Rotary Wing", symbolSet: "01" },
    { code: "110000", label: "Surface Vessel", symbolSet: "30" },
    { code: "320200", label: "Storage Facility", symbolSet: "25" },
    { code: "280900", label: "Shelter", symbolSet: "25" },
];

/**
 * Icon mapping tab component for configuring SIDC symbol mappings.
 * Persists via ConfigService ORM calls. Includes SIDC catalog search.
 *
 * Props:
 *   configService {ConfigService}
 *   configId      {Number}
 */
export class IconPicker extends Component {
    static template = "mystic_maps.IconPicker";
    static components = { SidcCatalogSearch };
    static props = {
        configService: Object,
        configId: Number,
    };

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.configStore = reactive(sandboxConfigStore, () => this.render());
        this.milsymbolHelper = new MilsymbolHelper();

        this.state = useState({
            editingMapping: null,
            // Default preview: Hostile Land Equipment — Tracked Vehicle
            previewSidc: "10061500001202000000",
            milsymbolAvailable: false,
            categories: [],
            categoryModel: null,
            saving: false,
        });

        this.identityOptions = SIDC_IDENTITY_OPTIONS;
        this.symbolSetOptions = SIDC_SYMBOL_SET_OPTIONS;
        this.entityPresets = ENTITY_PRESETS;

        onWillStart(async () => {
            this.state.milsymbolAvailable = MilsymbolHelper.isAvailable();
            this.state.categoryModel =
                this.configStore.config?.categoryModel || null;
            await this.loadCategories();
        });
    }

    /**
     * Get icon mappings from store.
     * @returns {Array}
     */
    get iconMappings() {
        return this.configStore.config?.iconMappings || [];
    }

    /**
     * Display name of the configured category model, or null.
     * @returns {String|null}
     */
    get importModelName() {
        return this.configStore.config?.categoryModelName || null;
    }

    /**
     * Start editing a mapping.
     * @param {Object} mapping - The mapping to edit
     */
    editMapping(mapping) {
        this.state.editingMapping = { ...mapping };
        this.updatePreview();
    }

    /**
     * Start creating a new mapping.
     */
    newMapping() {
        this.state.editingMapping = {
            id: null,
            name: "",
            categoryId: null,
            categoryName: null,
            sidcIdentity: "06",
            sidcSymbolSet: "15",
            sidcEntity: "120200",
            iconSize: 35,
        };
        this.updatePreview();
    }

    /**
     * Cancel editing.
     */
    cancelEdit() {
        this.state.editingMapping = null;
    }

    /**
     * Save the current mapping via ORM.
     */
    async saveMapping() {
        const mapping = this.state.editingMapping;
        if (!mapping || this.state.saving) {
            return;
        }

        this.state.saving = true;
        try {
            const vals = {
                name: mapping.name || null,
                category_id: mapping.categoryId || false,
                sidc_identity: mapping.sidcIdentity,
                sidc_symbol_set: mapping.sidcSymbolSet,
                sidc_entity: mapping.sidcEntity,
                icon_size: mapping.iconSize || 35,
            };

            if (mapping.id) {
                await this.props.configService.writeIconMapping(
                    mapping.id,
                    vals,
                    this.props.configId
                );
            } else {
                await this.props.configService.createIconMapping(
                    this.props.configId,
                    vals
                );
            }
            this.state.editingMapping = null;
        } finally {
            this.state.saving = false;
        }
    }

    /**
     * Delete a mapping via ORM.
     * @param {Number} mappingId - ID of the mapping to delete
     */
    async deleteMapping(mappingId) {
        await this.props.configService.unlinkIconMapping(
            mappingId,
            this.props.configId
        );
    }

    /**
     * Open the populate wizard dialog.
     */
    async populateMappings() {
        const action = await this.orm.call(
            "mystic.map.config",
            "action_open_populate_wizard",
            [this.props.configId]
        );
        await this.actionService.doAction(action, {
            onClose: async () => {
                await this.props.configService.reloadConfig(
                    this.props.configId
                );
            },
        });
    }

    /**
     * Build SIDC from mapping components.
     * @param {Object} mapping - Mapping with SIDC components
     * @returns {String} 20-character SIDC string
     */
    buildSidc(mapping) {
        const version = "10";
        const identity = mapping.sidcIdentity || "00";
        const symbolSet = mapping.sidcSymbolSet || "00";
        const status = "0";
        const hqTf = "0";
        const amplifier = "00";
        const entity = (mapping.sidcEntity || "000000").padEnd(6, "0").slice(0, 6);
        const mod1 = "00";
        const mod2 = "00";

        return `${version}${identity}${symbolSet}${status}${hqTf}${amplifier}${entity}${mod1}${mod2}`;
    }

    /**
     * Update the preview SIDC.
     */
    updatePreview() {
        if (this.state.editingMapping) {
            this.state.previewSidc = this.buildSidc(this.state.editingMapping);
        }
    }

    /**
     * Handle identity change.
     * @param {Event} ev - Change event
     */
    onIdentityChange(ev) {
        if (this.state.editingMapping) {
            this.state.editingMapping.sidcIdentity = ev.target.value;
            this.updatePreview();
        }
    }

    /**
     * Handle symbol set change.
     * @param {Event} ev - Change event
     */
    onSymbolSetChange(ev) {
        if (this.state.editingMapping) {
            this.state.editingMapping.sidcSymbolSet = ev.target.value;
            this.updatePreview();
        }
    }

    /**
     * Handle entity code change.
     * @param {Event} ev - Change event
     */
    onEntityChange(ev) {
        if (this.state.editingMapping) {
            this.state.editingMapping.sidcEntity = ev.target.value;
            this.updatePreview();
        }
    }

    /**
     * Handle name change.
     * @param {Event} ev - Change event
     */
    onNameChange(ev) {
        if (this.state.editingMapping) {
            this.state.editingMapping.name = ev.target.value;
        }
    }

    /**
     * Apply an entity preset.
     * @param {Object} preset - Preset with code and symbolSet
     */
    applyPreset(preset) {
        if (this.state.editingMapping) {
            this.state.editingMapping.sidcSymbolSet = preset.symbolSet;
            this.state.editingMapping.sidcEntity = preset.code;
            this.updatePreview();
        }
    }

    /**
     * Handle SIDC catalog selection.
     * @param {Object} selection - {id, name, sidc, symbolSetCode, entityCode}
     */
    onCatalogSelect(selection) {
        if (!this.state.editingMapping) {
            return;
        }
        if (selection.symbolSetCode) {
            this.state.editingMapping.sidcSymbolSet = selection.symbolSetCode;
        }
        if (selection.entityCode) {
            this.state.editingMapping.sidcEntity = selection.entityCode;
        }
        if (!this.state.editingMapping.name && selection.name) {
            this.state.editingMapping.name = selection.name;
        }
        this.updatePreview();
    }

    /**
     * Get preview image data URI.
     * @param {String} sidc - Symbol identification code
     * @returns {String|null} Data URI or null if unavailable
     */
    getPreviewUri(sidc) {
        if (!this.state.milsymbolAvailable) {
            return null;
        }
        return this.milsymbolHelper.getDataUri(
            sidc || this.state.previewSidc,
            { size: 50 }
        );
    }

    /**
     * Check if category selection is available.
     * @returns {Boolean}
     */
    get hasCategoryModel() {
        return Boolean(this.state.categoryModel);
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

    /**
     * Handle category selection change.
     * @param {Event} ev - Change event
     */
    onCategoryChange(ev) {
        if (this.state.editingMapping) {
            const id = ev.target.value ? parseInt(ev.target.value, 10) : null;
            const selected = this.state.categories.find((c) => c.id === id);
            this.state.editingMapping.categoryId = id;
            this.state.editingMapping.categoryName = selected?.name || null;
            if (!this.state.editingMapping.name && selected) {
                this.state.editingMapping.name = selected.name;
            }
        }
    }
}
