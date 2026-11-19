/** @odoo-module **/

import {Component, useExternalListener, useState} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";

/**
 * Whether a key pressed on this element is text being typed: a form control
 * or an editable area such as the HTML editor of a widget's note.
 *
 * @param {EventTarget} target
 * @returns {Boolean}
 */
export function isTyping(target) {
    return Boolean(
        target &&
            (target.isContentEditable ||
                target.closest?.("input, textarea, select, [contenteditable='true']"))
    );
}

export class ToggleFullscreenButton extends Component {
    static template = "mystic_reports_dashboard.ToggleFullscreenButton";
    static props = {
        targetRef: {type: Object, optional: true},
        // 'base' | 'compact'
        variant: {type: String, optional: true},
        // 'component' | 'page'
        fullscreenScope: {type: String, optional: true},
        title: {type: String, optional: true},
    };

    setup() {
        this.state = useState({
            isFullscreen: false,
        });

        useExternalListener(document, 'fullscreenchange', this._onFullscreenChange);
        // F is the page's: each widget has a button of its own too
        if (this.isPage) {
            useExternalListener(document, 'keydown', this._onKeyDown);
        }
    }

    get variant() {
        return this.props.variant || 'compact';
    }

    get isPage() {
        return this.props.fullscreenScope === 'page';
    }

    get buttonTitle() {
        if (this.props.title) {
            return this.props.title;
        }
        if (!this.isPage) {
            return this.buttonText;
        }
        return this.state.isFullscreen ? _t('Exit Fullscreen (F)') : _t('Enter Fullscreen (F)');
    }

    get buttonText() {
        return this.state.isFullscreen ? _t('Exit Fullscreen') : _t('Fullscreen');
    }

    /** The element this button puts in fullscreen */
    get target() {
        if (this.isPage) {
            return document.documentElement;
        }
        return this.props.targetRef?.el || this.__owl__.bdom.el.closest(".o_dashboard_widget");
    }

    /**
     * Whether this button's fullscreen is on: the page's, whatever is in
     * fullscreen, so that F leaves a widget's too; a widget's, only its own,
     * so that in the page's fullscreen it still enlarges its widget.
     */
    get targetIsFullscreen() {
        if (this.isPage) {
            return Boolean(document.fullscreenElement);
        }
        return Boolean(document.fullscreenElement) && document.fullscreenElement === this.target;
    }

    _onFullscreenChange() {
        this.state.isFullscreen = this.targetIsFullscreen;
    }

    _onKeyDown(ev) {
        // With a modifier the key is the browser's: Ctrl+F finds in the page
        if (ev.ctrlKey || ev.metaKey || ev.altKey || isTyping(ev.target)) {
            return;
        }
        if (ev.key === 'f' || ev.key === 'F') {
            ev.preventDefault();
            this.toggleFullscreen();
        }
    }

    /**
     * Enter this button's fullscreen, or leave it. A widget enlarged from
     * the page's fullscreen goes back to it on leaving: the browser keeps
     * the elements put in fullscreen as a stack.
     */
    async toggleFullscreen() {
        if (this.targetIsFullscreen) {
            try {
                await document.exitFullscreen();
            } catch (err) {
                console.error('Failed to exit fullscreen:', err);
            }
        } else {
            try {
                await this.target.requestFullscreen();
            } catch (err) {
                console.error('Failed to enter fullscreen:', err);
            }
        }
    }
}
