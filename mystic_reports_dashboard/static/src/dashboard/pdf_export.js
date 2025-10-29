/** @odoo-module **/

import { loadJS } from "@web/core/assets";

/**
 * PDF Export utility for Mystic Dashboard
 * Converts dashboard to portrait PDF using html2pdf.js loaded from CDN
 */

const HTML2PDF_CDN_URL = "https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.2/html2pdf.bundle.min.js";
let html2pdfLoaded = false;

/**
 * Ensures html2pdf.js library is loaded from CDN
 * @returns {Promise<void>}
 */
async function ensureHtml2PdfLoaded() {
    if (html2pdfLoaded && typeof window.html2pdf !== 'undefined') {
        return;
    }

    try {
        await loadJS(HTML2PDF_CDN_URL);
        html2pdfLoaded = true;
    } catch (error) {
        throw new Error(`Failed to load html2pdf library: ${error.message}`);
    }

    // Verify it's actually loaded
    if (typeof window.html2pdf === 'undefined') {
        throw new Error('html2pdf library loaded but not available on window object');
    }
}

/**
 * Converts original chart canvases to high-resolution images BEFORE cloning
 * This ensures we capture the actual rendered Chart.js content
 * @param {HTMLElement} element - The original dashboard element
 * @returns {Promise<Map>} Map of canvas indices to image URLs
 */
async function captureChartImages(element) {
    const originalCanvases = element.querySelectorAll('.o_dashboard_widget_chart canvas');
    const chartImageMap = new Map();

    for (let i = 0; i < originalCanvases.length; i++) {
        const originalCanvas = originalCanvases[i];
        try {
            // Ensure canvas has content
            if (originalCanvas.width === 0 || originalCanvas.height === 0) {
                console.warn('Chart canvas has zero dimensions, skipping:', i);
                continue;
            }

            // Create high-DPI image (2x scale for better quality)
            const scale = 2;
            const tempCanvas = document.createElement('canvas');
            tempCanvas.width = originalCanvas.width * scale;
            tempCanvas.height = originalCanvas.height * scale;

            const ctx = tempCanvas.getContext('2d');
            ctx.scale(scale, scale);
            ctx.drawImage(originalCanvas, 0, 0);

            // Convert to image
            const imageUrl = tempCanvas.toDataURL('image/png');
            chartImageMap.set(i, imageUrl);
        } catch (error) {
            console.error('Error converting chart canvas to image:', i, error);
        }
    }

    return chartImageMap;
}

/**
 * Replaces cloned canvases with pre-captured images
 * @param {HTMLElement} clonedElement - The cloned dashboard element
 * @param {Map} chartImageMap - Map of canvas indices to image URLs
 */
function replaceCanvasesWithImages(clonedElement, chartImageMap) {
    const clonedCanvases = clonedElement.querySelectorAll('.o_dashboard_widget_chart canvas');

    clonedCanvases.forEach((canvas, index) => {
        const imageUrl = chartImageMap.get(index);

        if (imageUrl) {
            const img = document.createElement('img');
            img.src = imageUrl;
            img.style.width = '100%';
            img.style.height = 'auto';
            img.style.maxWidth = '100%';
            img.style.display = 'block';

            // Replace canvas with image
            canvas.parentNode.replaceChild(img, canvas);
        } else {
            console.warn('No image found for chart canvas:', index);
        }
    });
}

/**
 * Applies smart widget sizing based on widget type and characteristics
 * Optimizes layout for portrait A4 PDF format
 * @param {HTMLElement} element - The cloned dashboard element
 */
function applySmartWidgetSizing(element) {
    // Find all widget containers
    const widgetContainers = element.querySelectorAll('.o_mystic_dashboard_widgets .row > div');

    widgetContainers.forEach(container => {
        const widget = container.querySelector('.o_dashboard_widget');
        if (!widget) return;

        // Determine widget type
        const chartWidget = widget.querySelector('.o_dashboard_widget_chart');
        const tableWidget = widget.querySelector('.o_dashboard_widget_table');

        if (chartWidget) {
            // Handle chart widgets
            const canvas = chartWidget.querySelector('canvas');
            const chartType = canvas ? canvas.getAttribute('data-chart-type') : null;

            if (chartType === 'pie') {
                // Pie charts: col-3 (25%) → 50%, others keep original
                if (container.classList.contains('col-3')) {
                    container.classList.add('pdf-width-50');
                }
            } else {
                // Line/Bar charts: Always 100% width
                container.classList.add('pdf-width-100');
            }
        } else if (tableWidget) {
            // Handle table widgets
            const table = tableWidget.querySelector('table');
            if (table) {
                // Count columns by checking first row headers
                const headerCells = table.querySelectorAll('thead tr:first-child th');
                const columnCount = headerCells.length;

                if (columnCount > 3) {
                    // Wide tables: Force 100% width
                    container.classList.add('pdf-width-100');
                }
                // Otherwise keep original width for narrow tables
            }
        }
        // Stat cards: Not implemented yet, keep original width
    });
}

/**
 * Prepares tables for PDF export by removing scroll constraints
 * @param {HTMLElement} element - The cloned dashboard element
 */
function prepareTablesForExport(element) {
    const tables = element.querySelectorAll('.o_dashboard_widget_table');

    tables.forEach(table => {
        // Remove scroll constraints to show full content
        table.style.maxHeight = 'none';
        table.style.overflow = 'visible';

        // Ensure table content is visible
        const tableElement = table.querySelector('table');
        if (tableElement) {
            tableElement.style.pageBreakInside = 'auto';
        }
    });
}

/**
 * Cleans up dashboard clone for PDF export
 * @param {HTMLElement} element - The cloned dashboard element
 */
function cleanupDashboardClone(element) {
    // Remove Odoo-specific elements that shouldn't appear in PDF
    const elementsToRemove = [
        '.o_control_panel',
        '.o_searchview',
        '.o_cp_action_menus',
    ];

    elementsToRemove.forEach(selector => {
        const els = element.querySelectorAll(selector);
        els.forEach(el => el.remove());
    });

    // Add PDF export class for specific styling
    element.classList.add('pdf-export');
}

/**
 * Exports the dashboard to PDF in portrait mode
 * @param {HTMLElement} dashboardElement - The dashboard container element
 * @param {string} dashboardName - Name of the dashboard for the filename
 * @returns {Promise<void>}
 */
export async function exportDashboardToPDF(dashboardElement, dashboardName = 'dashboard') {
    try {
        // Ensure html2pdf.js is loaded from CDN
        await ensureHtml2PdfLoaded();

        // STEP 1: Capture chart images from original canvases BEFORE cloning
        const chartImageMap = await captureChartImages(dashboardElement);

        // STEP 2: Clone the dashboard element to avoid modifying the original
        const clone = dashboardElement.cloneNode(true);

        // STEP 3: Prepare clone for export
        cleanupDashboardClone(clone);
        replaceCanvasesWithImages(clone, chartImageMap);
        applySmartWidgetSizing(clone);
        prepareTablesForExport(clone);

        // Configure html2pdf options for portrait A4
        const options = {
            margin: [10, 10, 10, 10], // top, right, bottom, left in mm
            filename: `${dashboardName.replace(/\s+/g, '_')}_${new Date().toISOString().split('T')[0]}.pdf`,
            image: {
                type: 'jpeg',
                quality: 0.98
            },
            html2canvas: {
                scale: 2, // High resolution
                useCORS: true,
                letterRendering: true,
                scrollY: 0,
                scrollX: 0,
            },
            jsPDF: {
                unit: 'mm',
                format: 'a4',
                orientation: 'portrait',
                compress: true
            },
            pagebreak: {
                mode: ['avoid-all', 'css', 'legacy'],
                before: '.o_dashboard_widget_page_break',
                after: '.o_dashboard_widget_page_break_after'
            }
        };

        // Generate and download PDF using the globally loaded html2pdf
        await window.html2pdf().set(options).from(clone).save();

    } catch (error) {
        console.error('Error exporting dashboard to PDF:', error);
        throw error;
    }
}
