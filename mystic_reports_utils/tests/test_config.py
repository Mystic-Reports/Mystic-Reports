"""
Test configuration for mystic_reports package.

This module handles the Python path setup for all test files.
Import this module at the top of your test files instead of manually manipulating sys.path.
"""

import sys
import os

# Add project root to Python path
_project_root = os.path.join(os.path.dirname(__file__), '..', '..')
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)