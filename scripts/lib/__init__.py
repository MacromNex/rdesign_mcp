"""
RDesign MCP Scripts Shared Library

This module contains common utility functions shared across all RDesign MCP scripts.
Functions are kept minimal and dependency-free where possible.
"""

__version__ = "1.0.0"
__author__ = "RDesign MCP Team"

import importlib

from .rdesign_core import (
    apply_secondary_structure_constraints,
    dot_bracket_from_sequence_and_pairs,
    dot_bracket_pairs,
    load_flat_config,
    load_secondary_structure,
    parse_pdb_entry,
    resolve_model_python,
    safe_load_pickle,
    safe_torch_load,
    sha256_file,
    validate_pdb_rna,
)

_LAZY_EXPORTS = {
    "set_seed": ("common", "set_seed"),
    "setup_device": ("common", "setup_device"),
    "to_device": ("common", "to_device"),
    "create_default_args": ("common", "create_default_args"),
    "load_config": ("common", "load_config"),
    "validate_paths": ("common", "validate_paths"),
    "analyze_nucleotide_composition": ("rna_utils", "analyze_nucleotide_composition"),
    "calculate_sequence_statistics": ("rna_utils", "calculate_sequence_statistics"),
    "convert_sequence_to_indices": ("rna_utils", "convert_sequence_to_indices"),
    "convert_indices_to_sequence": ("rna_utils", "convert_indices_to_sequence"),
    "get_rdesign_components": ("repo_interface", "get_rdesign_components"),
    "get_dataloader_components": ("repo_interface", "get_dataloader_components"),
    "lazy_import_rdesign": ("repo_interface", "lazy_import_rdesign"),
}


def __getattr__(name):
    if name not in _LAZY_EXPORTS:
        raise AttributeError(name)
    module_name, attribute = _LAZY_EXPORTS[name]
    value = getattr(importlib.import_module(f"{__name__}.{module_name}"), attribute)
    globals()[name] = value
    return value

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
    'lazy_import_rdesign',

    # Shared RDesign core
    'apply_secondary_structure_constraints',
    'dot_bracket_from_sequence_and_pairs',
    'dot_bracket_pairs',
    'load_flat_config',
    'load_secondary_structure',
    'parse_pdb_entry',
    'resolve_model_python',
    'safe_load_pickle',
    'safe_torch_load',
    'sha256_file',
    'validate_pdb_rna',
    'set_seed',
    'setup_device',
    'to_device',
    'create_default_args',
    'load_config',
    'validate_paths',
    'analyze_nucleotide_composition',
    'calculate_sequence_statistics',
    'convert_sequence_to_indices',
    'convert_indices_to_sequence',
    'get_rdesign_components',
    'get_dataloader_components',
    'lazy_import_rdesign',
]
