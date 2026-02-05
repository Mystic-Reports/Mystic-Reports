/** @odoo-module */

import { Component, onWillStart, reactive, useState } from "@odoo/owl";
import { MilsymbolHelper } from "../../utils/milsymbol_helper.esm";
import { sandboxConfigStore } from "../../stores/sandbox_config_store.esm";
import { useService } from "@web/core/utils/hooks";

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

// Common entity presets based on MIL-STD-2525D / APP-6D
// Entity code format: EE TT SS (entity + entity_type + entity_subtype)
const ENTITY_PRESETS = [
    // Land Unit (symbolset 10)
    { code: "121100", label: "Infantry", symbolSet: "10" },
    { code: "130100", label: "Air Defense", symbolSet: "10" },
    { code: "130300", label: "Artillery", symbolSet: "10" },
    { code: "110700", label: "Signal/Antenna", symbolSet: "10" },
    // Land Equipment (symbolset 15)
    { code: "120200", label: "Tank", symbolSet: "15" },
    { code: "120100", label: "Armored Vehicle", symbolSet: "15" },
    { code: "140100", label: "Transport Vehicle", symbolSet: "15" },
    { code: "111600", label: "MLRS", symbolSet: "15" },
    { code: "130100", label: "Bridge", symbolSet: "15" },
    { code: "210100", label: "Mine", symbolSet: "15" },
    // Air (symbolset 01)
    { code: "110400", label: "UAV/Drone", symbolSet: "01" },
    { code: "110100", label: "Fixed Wing", symbolSet: "01" },
    { code: "110200", label: "Rotary Wing", symbolSet: "01" },
    // Sea Surface (symbolset 30)
    { code: "110000", label: "Watercraft", symbolSet: "30" },
    // Land Installation Control (symbolset 25)
    { code: "320200", label: "Ammo Storage", symbolSet: "25" },
    { code: "280900", label: "Shelter", symbolSet: "25" },
];

/**
 * Icon picker component for configuring military symbol mappings.
 */
export class IconPicker extends Component {
    static template = "mystic_maps.IconPicker";

    setup() {
        this.orm = useService("orm");
        this.configStore = reactive(sandboxConfigStore, () => this.render());
        this.milsymbolHelper = new MilsymbolHelper();

        this.state = useState({
            mappings: [],
            editingMapping: null,
            // Default: Hostile Land Equipment Tank
            previewSidc: "10061500001202000000",
            milsymbolAvailable: false,
            // Available categories to map (from configured model)
            categories: [],
            // Category model from config
            categoryModel: null,
        });

        this.identityOptions = SIDC_IDENTITY_OPTIONS;
        this.symbolSetOptions = SIDC_SYMBOL_SET_OPTIONS;
        this.entityPresets = ENTITY_PRESETS;

        onWillStart(async () => {
            this.state.milsymbolAvailable = MilsymbolHelper.isAvailable();
            this.state.categoryModel = this.configStore.config?.categoryModel || null;
            this.loadMappings();
            await this.loadCategories();
        });
    }

    /**
     * Load icon mappings from store.
     */
    loadMappings() {
        this.state.mappings = this.configStore.config?.iconMappings || [];
    }

    /**
     * Get icon mappings.
     */
    get iconMappings() {
        return this.configStore.config?.iconMappings || [];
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
            // Tank by default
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
     * Save the current mapping.
     */
    async saveMapping() {
        const mapping = this.state.editingMapping;
        if (!mapping) return;

        // Build SIDC
        const sidc = this.buildSidc(mapping);
        mapping.sidc = sidc;

        // Update store
        sandboxConfigStore.updateIconMapping(mapping);

        this.state.editingMapping = null;
    }

    /**
     * Delete a mapping.
     * @param {String|Number} mappingId - ID of the mapping to delete
     */
    deleteMapping(mappingId) {
        sandboxConfigStore.removeIconMapping(mappingId);
    }

    /**
     * Build SIDC from mapping components.
     * Format: VV II SS S H AA EEEEEE MM MM (20 chars)
     * VV=version(10), II=identity(2-digit), SS=symbolset, S=status,
     * H=hqtf, AA=amplifier, EEEEEE=entity, MM=mod1, MM=mod2
     * @param {Object} mapping - Mapping with SIDC components
     * @returns {String} 20-character SIDC string
     */
    buildSidc(mapping) {
        const version = "10";
        // 2-digit identity code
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
     * Get preview image data URI.
     * @param {String} sidc - Symbol identification code
     * @returns {String|null} Data URI or null if unavailable
     */
    getPreviewUri(sidc) {
        if (!this.state.milsymbolAvailable) {
            return null;
        }
        return this.milsymbolHelper.getDataUri(sidc || this.state.previewSidc, { size: 50 });
    }

    /**
     * Get identity color for display.
     * @param {String} identityValue - 2-digit identity code
     * @returns {String} CSS color value
     */
    getIdentityColor(identityValue) {
        const option = this.identityOptions.find(o => o.value === identityValue);
        return option?.color || "#CCCCCC";
    }

    /**
     * Check if category selection is available.
     * @returns {Boolean} True if a category model is configured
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
            // Try to load with active filter first, fall back to no filter
            let domain = [];
            try {
                // Check if model has 'active' field
                const fields = await this.orm.call(model, "fields_get", [["active"]]);
                if (fields.active) {
                    domain = [["active", "=", true]];
                }
            } catch (e) {
                // Model might not have active field, use empty domain
            }

            const records = await this.orm.searchRead(
                model,
                domain,
                ["id", "name"],
                { order: "name", limit: 500 }
            );
            this.state.categories = records;
        } catch (e) {
            // Model might not exist or be inaccessible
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
            const selected = this.state.categories.find(c => c.id === id);
            this.state.editingMapping.categoryId = id;
            this.state.editingMapping.categoryName = selected?.name || null;
            // Auto-fill name if empty
            if (!this.state.editingMapping.name && selected) {
                this.state.editingMapping.name = selected.name;
            }
        }
    }
}
