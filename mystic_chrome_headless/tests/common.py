from unittest.mock import patch

from odoo.tools import config

from odoo.addons.mystic_chrome_headless.tools import chrome


def run_chrome_without_sandbox(case):
    """Start Chrome for the test as Odoo starts its own test browser, without
    the sandbox: a container may refuse it to a user other than root, and
    Chrome then does not start at all.

    :param case: the test case, which undoes this when it ends
    """
    section = {**config.misc.get(chrome.SECTION, {}), "no_sandbox": True}
    case.startPatcher(patch.dict(config.misc, {chrome.SECTION: section}))
