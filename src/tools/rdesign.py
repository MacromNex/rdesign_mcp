"""Public, FastMCP-independent RDesign tool helpers."""

import sys
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from lib.rdesign_core import (  # noqa: E402,F401
    OFFICIAL_CHECKPOINT_SHA256,
    OFFICIAL_TEST_DATA_SHA256,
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
    validate_pdb_rna as validate_rna_structure,
)
