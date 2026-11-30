"""Dependency-light RDesign helpers shared by MCP tools and model scripts.

This module deliberately avoids importing FastMCP. It can therefore run in the
Python 3.9 model environment while the MCP server runs under Python 3.10.
"""

from __future__ import annotations

import hashlib
import json
import os
import pickle
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Sequence, Union

RNA_RESIDUES = {"A", "U", "G", "C", "ADE", "URA", "GUA", "CYT"}
RNA_NUCLEOTIDES = "AUCG"
BACKBONE_ATOMS = ("P", "O5'", "C5'", "C4'", "C3'", "O3'")
BASE_PAIR_MAP = {0: 1, 1: 0, 2: 3, 3: 2}
VALID_BASE_PAIRS = {(0, 1), (1, 0), (2, 3), (3, 2)}
OFFICIAL_CHECKPOINT_SHA256 = {
    "f7ed0944fcd03526e770b1a82ada4c48d29cabde170a65fe9278590b993d69ed"
}
OFFICIAL_TEST_DATA_SHA256 = {
    "c0046c02be5d3d51722980eecb93557ad340181b6e25181620716321363bc491"
}


def sha256_file(path: Union[str, Path]) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_within(path: Union[str, Path], root: Union[str, Path]) -> Path:
    resolved = Path(path).expanduser().resolve()
    trusted = Path(root).expanduser().resolve()
    try:
        resolved.relative_to(trusted)
    except ValueError as exc:
        raise ValueError(f"Path is outside trusted root {trusted}: {resolved}") from exc
    return resolved


class _RestrictedUnpickler(pickle.Unpickler):
    """Reject callables capable of arbitrary code execution."""

    _ALLOWED_BUILTINS = {
        "set",
        "frozenset",
        "slice",
        "range",
        "complex",
        "bytearray",
        "bytes",
        "dict",
        "list",
        "tuple",
        "int",
        "float",
        "bool",
        "str",
    }

    def find_class(self, module: str, name: str):
        if module == "builtins" and name in self._ALLOWED_BUILTINS:
            return super().find_class(module, name)
        if module.startswith("numpy") and (
            name in {"ndarray", "dtype", "scalar"}
            or "_reconstruct" in name
            or name in {"_frombuffer", "ScalarType"}
        ):
            return super().find_class(module, name)
        if module == "collections" and name in {"OrderedDict", "defaultdict"}:
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"Blocked unsafe pickle global: {module}.{name}")


def safe_load_pickle(
    path: Union[str, Path],
    *,
    trusted_root: Union[str, Path, None] = None,
    allowed_sha256: Optional[Iterable[str]] = None,
) -> Any:
    source = Path(path).expanduser().resolve()
    if trusted_root is not None:
        ensure_within(source, trusted_root)
    if not source.is_file():
        raise FileNotFoundError(f"Dataset file not found: {source}")
    if allowed_sha256 is not None:
        allowed = {value.lower() for value in allowed_sha256}
        if sha256_file(source) not in allowed:
            raise ValueError(f"Dataset checksum is not allowlisted: {source}")
    with source.open("rb") as handle:
        return _RestrictedUnpickler(handle).load()


def default_trusted_root() -> Path:
    """Trusted data volume; RDESIGN_TRUSTED_ROOT overrides it (as in src/server.py)."""
    return Path(os.environ.get("RDESIGN_TRUSTED_ROOT", "/data1024"))


def safe_torch_load(
    path: Union[str, Path],
    *,
    map_location="cpu",
    trusted_root: Union[str, Path, None] = None,
    allowed_sha256: Optional[Iterable[str]] = None,
):
    """Load only allowlisted checkpoints from the trusted data volume.

    PyTorch 1.11 has no ``weights_only`` option, so the checksum allowlist is
    the trust boundary that prevents arbitrary pickle execution.
    """

    source = ensure_within(path, trusted_root or default_trusted_root())
    if not source.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {source}")
    allowed = set(OFFICIAL_CHECKPOINT_SHA256)
    allowed.update(value.lower() for value in (allowed_sha256 or ()))
    allowed.update(
        value.strip().lower()
        for value in os.environ.get("RDESIGN_ALLOWED_CHECKPOINT_SHA256", "").split(",")
        if value.strip()
    )
    digest = sha256_file(source)
    if digest not in allowed:
        raise ValueError(f"Checkpoint checksum is not allowlisted: {digest}")
    import torch

    return torch.load(source, map_location=map_location)


def validate_pdb_rna(path: Union[str, Path]) -> Dict[str, Any]:
    source = Path(path).expanduser()
    if not source.is_file():
        return {"status": "error", "is_valid": False, "error": f"File not found: {source}"}
    if source.suffix.lower() != ".pdb":
        return {
            "status": "error",
            "is_valid": False,
            "error": "File does not have .pdb extension",
        }

    atom_lines = 0
    rna_residues = set()
    unsupported_residues = set()
    backbone_by_residue: Dict[tuple[str, str, str], set[str]] = {}
    try:
        with source.open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if not line.startswith("ATOM"):
                    continue
                atom_lines += 1
                residue = line[17:20].strip().upper()
                atom = line[12:16].strip()
                if residue in RNA_RESIDUES:
                    key = (line[21:22], line[22:26], residue)
                    rna_residues.add(key)
                    backbone_by_residue.setdefault(key, set()).add(atom)
                else:
                    unsupported_residues.add(residue)
                float(line[30:38])
                float(line[38:46])
                float(line[46:54])
    except (OSError, ValueError) as exc:
        return {"status": "error", "is_valid": False, "error": f"Validation failed: {exc}"}

    if atom_lines == 0:
        return {"status": "error", "is_valid": False, "error": "No ATOM records found in PDB file"}
    if not rna_residues:
        return {
            "status": "error",
            "is_valid": False,
            "error": "No RNA nucleotide residues found in PDB file",
            "unsupported_residues": sorted(unsupported_residues)[:20],
        }
    incomplete = [
        key
        for key, atoms in backbone_by_residue.items()
        if len(atoms.intersection(BACKBONE_ATOMS)) < 5
    ]
    if incomplete:
        return {
            "status": "error",
            "is_valid": False,
            "error": "RNA residues are missing required backbone atoms",
            "incomplete_residues": [list(key) for key in incomplete[:20]],
        }
    return {
        "status": "success",
        "file": str(source),
        "atom_count": atom_lines,
        "rna_residue_count": len(rna_residues),
        "is_valid": True,
    }


def load_secondary_structure(path: Union[str, Path]) -> str:
    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Secondary structure file not found: {source}")
    if source.suffix.lower() == ".npy":
        import numpy as np

        value = np.load(source, allow_pickle=False)
        if value.shape != ():
            raise ValueError("SS .npy must contain one dot-bracket string")
        text = str(value.item())
    else:
        text = source.read_text(encoding="utf-8").strip()
    if not text or any(char not in ".()" for char in text):
        raise ValueError("Secondary structure must be a dot-bracket string")
    depth = 0
    for char in text:
        depth += char == "("
        depth -= char == ")"
        if depth < 0:
            raise ValueError("Secondary structure has unbalanced closing bracket")
    if depth:
        raise ValueError("Secondary structure has unbalanced opening bracket")
    return text


def dot_bracket_pairs(structure: str) -> list[tuple[int, int]]:
    stack: list[int] = []
    pairs: list[tuple[int, int]] = []
    for index, char in enumerate(structure):
        if char == "(":
            stack.append(index)
        elif char == ")":
            if not stack:
                raise ValueError("Unbalanced dot-bracket structure")
            pairs.append((stack.pop(), index))
    if stack:
        raise ValueError("Unbalanced dot-bracket structure")
    return pairs


def dot_bracket_from_sequence_and_pairs(
    sequence: str, pairs: Sequence[tuple[int, int]]
) -> str:
    structure = ["."] * len(sequence)
    for left, right in pairs:
        if not (0 <= left < right < len(sequence)):
            raise ValueError(f"Invalid base-pair position: {(left, right)}")
        structure[left] = "("
        structure[right] = ")"
    return "".join(structure)


def load_flat_config(path: Union[str, Path], configs_dir: Union[str, Path]) -> Dict[str, Any]:
    """Load nested presets into the flat namespace used by model scripts."""

    configs_root = Path(configs_dir).expanduser().resolve()
    current = Path(path).expanduser().resolve()
    ensure_within(current, configs_root)
    chain: list[Path] = []
    seen: set[Path] = set()
    while True:
        if current in seen:
            raise ValueError(f"Configuration inheritance cycle at {current}")
        seen.add(current)
        chain.append(current)
        data = json.loads(current.read_text(encoding="utf-8"))
        parent = data.get("inherits_from")
        if not parent:
            break
        current = (current.parent / parent).resolve()
        ensure_within(current, configs_root)

    merged: Dict[str, Any] = {}
    for item in reversed(chain):
        data = json.loads(item.read_text(encoding="utf-8"))
        data.pop("inherits_from", None)
        merged.update(data)

    flat: Dict[str, Any] = {}
    for section in ("model", "processing", "rna", "constraints", "evaluation", "data_loading", "output"):
        value = merged.get(section)
        if isinstance(value, dict):
            flat.update(value)
    for key, value in merged.items():
        if not isinstance(value, dict):
            flat[key] = value
    return flat


def apply_secondary_structure_constraints(
    log_probs,
    ss_pos,
    ss_pair,
    mask,
    config,
    *,
    apply: bool = True,
):
    """Return constrained log-probabilities and the number of corrected pairs."""

    import torch

    constrained = log_probs.clone()
    if not apply:
        return constrained, 0
    if ss_pos.numel() != constrained.shape[0]:
        raise ValueError("ss_pos length must match flattened nucleotide logits")
    paired_positions = ss_pos.bool()
    if paired_positions.any():
        constrained[paired_positions] = constrained[paired_positions] / float(config["ss_temp"])

    predicted = constrained.argmax(dim=-1)
    nonzero = (mask == 1).nonzero()
    offset = int(nonzero[0, 0]) if nonzero.numel() else 0
    if not ss_pair and ss_pos.bool().any():
        # The upstream featurizer only pairs canonical A-U/C-G nucleotides.
        # Reconstruct the requested dot-bracket pair set without that filter.
        residue_count = int(mask.sum().item())
        pair_positions = paired_positions.nonzero().flatten().tolist()
        if len(pair_positions) == 2:
            ss_pair = [(pair_positions[0], pair_positions[1])]
    corrected = 0
    for left, right in ss_pair:
        if left is None or right is None or right >= predicted.shape[0]:
            continue
        left_pos = offset + int(left)
        right_pos = offset + int(right)
        if (int(predicted[left_pos]), int(predicted[right_pos])) in VALID_BASE_PAIRS:
            continue
        left_conf = constrained[left_pos, predicted[left_pos]]
        right_conf = constrained[right_pos, predicted[right_pos]]
        target = right if left_conf >= right_conf else left
        source = left if target == right else right
        target_pos = right_pos if target == right else left_pos
        source_pos = left_pos if target == right else right_pos
        compatible = BASE_PAIR_MAP[int(predicted[source_pos])]
        constrained[target_pos] = torch.finfo(constrained.dtype).min
        constrained[target_pos, compatible] = 0.0
        predicted[target_pos] = compatible
        corrected += 1
    return constrained, corrected


def parse_pdb_entry(path: Union[str, Path], ss: Optional[str] = None) -> Dict[str, Any]:
    source = Path(path).expanduser()
    validation = validate_pdb_rna(source)
    if not validation["is_valid"]:
        raise ValueError(validation["error"])
    residues: Dict[tuple[str, str, str], Dict[str, tuple[float, float, float]]] = {}
    order: list[tuple[str, str, str]] = []
    with source.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.startswith("ATOM"):
                continue
            residue_name = line[17:20].strip().upper()
            if residue_name not in RNA_RESIDUES:
                continue
            key = (line[21:22], line[22:26], residue_name)
            atom = line[12:16].strip()
            if key not in residues:
                residues[key] = {}
                order.append(key)
            residues[key][atom] = (
                float(line[30:38]),
                float(line[38:46]),
                float(line[46:54]),
            )
    mapping = {"ADE": "A", "URA": "U", "GUA": "G", "CYT": "C", "A": "A", "U": "U", "G": "G", "C": "C"}
    sequence = "".join(mapping[key[2]] for key in order)
    structure = ss if ss is not None else "." * len(sequence)
    if len(structure) != len(sequence):
        raise ValueError("Secondary structure length does not match PDB RNA sequence")
    coords = {atom: [] for atom in BACKBONE_ATOMS}
    for key in order:
        for atom in BACKBONE_ATOMS:
            coords[atom].append(residues[key].get(atom, (float("nan"),) * 3))
    return {
        "name": source.stem,
        "seq": sequence,
        "ss": structure,
        "cluster": 0,
        "coords": coords,
    }


def resolve_model_python(value: Optional[str] = None) -> str:
    import os
    import sys

    candidate = value or os.environ.get("RDESIGN_MODEL_PYTHON")
    if not candidate:
        raise RuntimeError("RDESIGN_MODEL_PYTHON must point to the isolated model interpreter")
    interpreter = Path(candidate).expanduser().resolve()
    if not interpreter.is_file():
        raise FileNotFoundError(f"Model interpreter not found: {interpreter}")
    return str(interpreter)
