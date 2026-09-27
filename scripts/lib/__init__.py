"""
RDesign MCP Scripts Shared Library

This module contains common utility functions shared across all RDesign MCP scripts.
Functions are kept minimal and dependency-free where possible.
"""

__version__ = "1.0.0"
__author__ = "RDesign MCP Team"

from .common import (
    set_seed,
    setup_device,
    to_device,
    create_default_args,
    load_config,
    validate_paths
)

from .rna_utils import (
    analyze_nucleotide_composition,
    calculate_sequence_statistics,
    convert_sequence_to_indices,
    convert_indices_to_sequence
)

from .repo_interface import (
    get_rdesign_components,
    get_dataloader_components,
    lazy_import_rdesign
)

__all__ = [
    # Common utilities
    'set_seed',
    'setup_device',
    'to_device',
    'create_default_args',
    'load_config',
    'validate_paths',

    # RNA utilities
    'analyze_nucleotide_composition',
    'calculate_sequence_statistics',
    'convert_sequence_to_indices',
    'convert_indices_to_sequence',

    # Repository interface
    'get_rdesign_components',
    'get_dataloader_components',
    'lazy_import_rdesign'
]