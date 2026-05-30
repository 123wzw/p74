"""
Enzyme Checker Module for CLI
Reuses the backend enzyme_checker module with CLI-specific enhancements.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'backend', 'core'))

from enzyme_checker import (
    EnzymeChecker,
    EnzymeInfo,
    SiteHit,
    SequenceResult,
    COMMON_ENZYMES,
    check_enzymes,
    batch_check_enzymes,
)

__all__ = [
    'EnzymeChecker',
    'EnzymeInfo',
    'SiteHit',
    'SequenceResult',
    'COMMON_ENZYMES',
    'check_enzymes',
    'batch_check_enzymes',
]
