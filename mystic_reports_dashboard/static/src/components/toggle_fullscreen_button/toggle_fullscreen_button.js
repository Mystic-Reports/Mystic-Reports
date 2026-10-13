/** @odoo-module **/

import {Component, onWillUnmount, useState} from "@odoo/owl";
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

        this.fullscreenChangeHandler = this._onFullscreenChange.bind(this);
        document.addEventListener('fullscreenchange', this.fullscreenChangeHandler);

        // F is the page's: each widget has a button of its own too
        this.keydownHandler = this._onKeyDown.bind(this);
        if (this.isPage) {
            document.addEventListener('keydown', this.keydownHandler);
        }

        onWillUnmount(() => {
            document.removeEventListener('fullscreenchange', this.fullscreenChangeHandler);
            document.removeEventListener('keydown', this.keydownHandler);
        });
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

    _onFullscreenChange() {
        this.state.isFullscreen = Boolean(document.fullscreenElement);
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

    async toggleFullscreen() {
        const scope = this.props.fullscreenScope || 'component';
        let target = scope === 'page'? document.documentElement : this.props.targetRef.el;

        if (!target) {
            // Fallback: find the closest fullscreen container
            target = this.__owl__.bdom.el.closest('.o_dashboard_widget');
        }

        if (document.fullscreenElement) {
            try {
                await document.exitFullscreen();
            } catch (err) {
                console.error('Failed to exit fullscreen:', err);
            }
        } else {
            try {
                await target.requestFullscreen();
            } catch (err) {
                console.error('Failed to enter fullscreen:', err);
            }
        }
    }
}
