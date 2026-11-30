#!/usr/bin/env python3
"""
Script: rna_sequence_design.py
Description: Design RNA sequences that fold into specified tertiary structures

Original Use Case: examples/use_case_1_rna_sequence_design.py
Dependencies Removed: Inlined utility functions, lazy-loaded repo modules

Usage:
    python scripts/rna_sequence_design.py --input <data_root> --checkpoint <model.pth> --output <output.json>

Example:
    python scripts/rna_sequence_design.py --input data/RNAsolo/ --checkpoint repo/RDesign/checkpoints/checkpoint.pth --output results/design.json
"""

# ==============================================================================
# Minimal Imports (only essential packages)
# ==============================================================================
import argparse
import json
import os
import sys
from pathlib import Path
from typing import Union, Optional, Dict, Any, List, Tuple
import numpy as np
import torch

from lib.rdesign_core import (
    default_trusted_root,
    apply_secondary_structure_constraints as _apply_constraints,
    load_flat_config,
    load_secondary_structure,
    parse_pdb_entry,
    safe_load_pickle,
    safe_torch_load,
)

# ==============================================================================
# Configuration (extracted from use case)
# ==============================================================================
DEFAULT_CONFIG = {
    # Model parameters
    "hidden": 128,
    "k_neighbors": 30,
    "vocab_size": 4,
    "num_encoder_layers": 3,
    "num_decoder_layers": 3,
    "dropout": 0.1,
    "smoothing": 0.1,
    "ss_temp": 0.5,

    # Feature parameters
    "node_feat_types": ["angle", "distance", "direction"],
    "edge_feat_types": ["orientation", "distance", "direction"],

    # Processing parameters
    "seed": 111,
    "batch_size": 1,
    "weigth_clu_con": 0.5,
    "weigth_sam_con": 0.5,

    # RNA alphabet
    "alphabet": "AUCG"
}

# ==============================================================================
# Inlined Utility Functions (simplified from repo)
# ==============================================================================

def set_seed(seed: int) -> None:
    """Set random seeds for reproducibility. Inlined from repo/RDesign/utils.py"""
    import random
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False

def setup_device(device: str) -> torch.device:
    """Setup computing device"""
    if device == 'auto':
        return torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    return torch.device(device)

def to_device(tensors: Tuple, device: torch.device) -> Tuple:
    """Move tensors to device, handling both numpy arrays and PyTorch tensors"""
    result = []
    for t in tensors:
        if isinstance(t, np.ndarray):
            result.append(torch.from_numpy(t).to(device))
        else:
            result.append(t.to(device))
    return tuple(result)

def create_default_args(config: Dict[str, Any]) -> argparse.Namespace:
    """Create default arguments namespace from config"""
    args = argparse.Namespace()
    for key, value in config.items():
        setattr(args, key, value)
    return args

# ==============================================================================
# Lazy-loaded Repo Functions (minimal wrapper)
# ==============================================================================

def get_repo_components():
    """Lazy load repo components to minimize startup time."""
    repo_path = Path(__file__).parent.parent / "repo" / "RDesign"
    sys.path.insert(0, str(repo_path))

    try:
        from methods import RDesign
        from API import load_data
        from API.featurizer import featurize_HC
        return RDesign, load_data, featurize_HC
    except ImportError as e:
        raise ImportError(f"Cannot load RDesign modules. Ensure repo is available: {e}")

# ==============================================================================
# Core Function (main logic extracted from use case)
# ==============================================================================

def run_rna_sequence_design(
    checkpoint_path: Union[str, Path],
    data_root: Optional[Union[str, Path]] = None,
    output_file: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    pdb_file: Optional[Union[str, Path]] = None,
    ss_file: Optional[Union[str, Path]] = None,
    apply_ss_constraints: Optional[bool] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Design RNA sequences from tertiary structures using RDesign.

    Args:
        data_root: Path to dataset root directory
        checkpoint_path: Path to RDesign model checkpoint
        output_file: Path to save output (optional)
        config: Configuration dict (uses DEFAULT_CONFIG if not provided)
        **kwargs: Override specific config parameters

    Returns:
        Dict containing:
            - results: List of design results per structure
            - summary: Overall statistics
            - output_file: Path to output file (if saved)
            - metadata: Execution metadata

    Example:
        >>> result = run_rna_sequence_design("data/RNAsolo/", "model.pth", "output.json")
        >>> print(f"Processed {len(result['results'])} structures")
    """
    # Setup
    data_root = Path(data_root) if data_root is not None else None
    checkpoint_path = Path(checkpoint_path)
    config = {**DEFAULT_CONFIG, **(config or {}), **kwargs}

    # Validation
    if data_root is not None and not data_root.exists():
        raise FileNotFoundError(f"Data root not found: {data_root}")
    if pdb_file is None and data_root is None:
        raise ValueError("Either pdb_file or data_root is required")
    if pdb_file is not None and not Path(pdb_file).is_file():
        raise FileNotFoundError(f"PDB file not found: {pdb_file}")
    if not checkpoint_path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    # Setup device and seed
    device_name = kwargs.get("device", config.get("device", "auto"))
    if device_name == -1:
        device_name = "cpu"
    elif isinstance(device_name, int) and device_name >= 0:
        device_name = f"cuda:{device_name}"
    device = setup_device(str(device_name))
    set_seed(config['seed'])

    print(f"=== RDesign RNA Sequence Design ===")
    print(f"Input: {pdb_file if pdb_file is not None else data_root}")
    print(f"Checkpoint: {checkpoint_path}")
    print(f"Device: {device}")
    print()

    # Load components
    RDesign, load_data, featurize_HC = get_repo_components()

    # Initialize model
    args = create_default_args(config)
    method = RDesign(args, device, steps_per_epoch=1)

    # Load checkpoint
    state_dict = safe_torch_load(checkpoint_path, map_location=device)
    method.model.load_state_dict(state_dict)
    method.model.eval()

    print(f"Model loaded with {sum(p.numel() for p in method.model.parameters()):,} parameters")

    structure = load_secondary_structure(ss_file) if ss_file is not None else None
    if pdb_file is not None:
        entries = [parse_pdb_entry(pdb_file, structure)]
    else:
        dataset_file = data_root / "test_data.pt"
        if not dataset_file.is_file():
            raise FileNotFoundError(f"Test dataset not found: {dataset_file}")
        entries = safe_load_pickle(
            dataset_file,
            trusted_root=default_trusted_root(),
            allowed_sha256=None,
        )
        if structure is not None and len(entries) == 1:
            entries[0] = {**entries[0], "ss": structure}
    if not entries:
        raise ValueError("No structures found for sequence design")
    print(f"Loaded test data with {len(entries)} samples")

    if apply_ss_constraints is None:
        configured_constraints = config.get("apply_ss_constraints")
        if configured_constraints is None:
            configured_constraints = ss_file is not None
        apply_ss_constraints = bool(configured_constraints)

    # Process sequences
    results = []
    alphabet = config['alphabet']

    with torch.no_grad():
        for batch_idx, entry in enumerate(entries):
            batch_data = featurize_HC([entry])
            X, S, mask, lengths, clus, ss_pos, ss_pair, names = batch_data
            X, S, mask, ss_pos = to_device((X, S, mask, ss_pos), device)

            # Get model predictions
            logits, gt_S = method.model.sample(X=X, S=S, mask=mask)
            log_probs = torch.log_softmax(logits, dim=-1)

            raw_log_probs = log_probs
            constrained_log_probs, corrected_pairs = _apply_constraints(
                log_probs,
                ss_pos[mask == 1].long(),
                ss_pair[0],
                mask,
                config,
                apply=bool(apply_ss_constraints),
            )

            # Get predicted sequence
            S_pred = torch.argmax(constrained_log_probs, dim=1)

            # Metrics are always computed from unconstrained likelihoods.
            recovery = S_pred.eq(gt_S).float().mean().cpu().numpy()
            loss = torch.nn.functional.nll_loss(raw_log_probs, gt_S, reduction='mean')
            perplexity = torch.exp(loss).cpu().numpy()

            # Convert to sequence strings
            sequence = ''.join([alphabet[i] for i in S_pred.cpu().numpy()])
            true_sequence = ''.join([alphabet[i] for i in gt_S.cpu().numpy()])

            # Store results
            result = {
                'batch_idx': batch_idx,
                'structure_name': names[0] if names else f'structure_{batch_idx}',
                'predicted_sequence': sequence,
                'true_sequence': true_sequence,
                'recovery': float(recovery),
                'perplexity': float(perplexity),
                'length': len(sequence),
                'corrected_pairs': corrected_pairs,
                'ss_applied': bool(apply_ss_constraints),
            }
            results.append(result)

            print(f"Batch {batch_idx}: {result['structure_name']} "
                  f"Recovery: {result['recovery']:.4f} "
                  f"Perplexity: {result['perplexity']:.4f}")

    # Calculate summary statistics
    recoveries = [r['recovery'] for r in results]
    perplexities = [r['perplexity'] for r in results]

    summary = {
        'num_structures': len(results),
        'mean_recovery': float(np.mean(recoveries)),
        'median_recovery': float(np.median(recoveries)),
        'std_recovery': float(np.std(recoveries)),
        'mean_perplexity': float(np.mean(perplexities)),
        'std_perplexity': float(np.std(perplexities))
    }

    # Prepare output
    output_data = {
        'results': results,
        'summary': summary,
        'metadata': {
            'data_root': str(data_root) if data_root is not None else None,
            'pdb_file': str(pdb_file) if pdb_file is not None else None,
            'ss_file': str(ss_file) if ss_file is not None else None,
            'checkpoint': str(checkpoint_path),
            'device': str(device),
            'config': config,
            'ss_contract': 'dot-bracket',
        }
    }

    # Save output if requested
    output_path = None
    if output_file:
        output_path = Path(output_file)
        if output_path.suffix.lower() != '.json':
            output_path = output_path / 'output.json'
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            json.dump(output_data, f, indent=2)
        print(f"\nResults saved to: {output_path}")

    print(f"\n=== Summary ===")
    print(f"Processed: {summary['num_structures']} structures")
    print(f"Mean Recovery: {summary['mean_recovery']:.4f} ± {summary['std_recovery']:.4f}")
    print(f"Mean Perplexity: {summary['mean_perplexity']:.4f} ± {summary['std_perplexity']:.4f}")

    output_data['output_file'] = str(output_path) if output_path else None
    return output_data

def apply_secondary_structure_constraints(log_probs, ss_pos, ss_pair, mask, config):
    """Apply dot-bracket constraints and return constrained logits."""
    if hasattr(ss_pos, "dim") and getattr(ss_pos, "dim", lambda: 0)() > 1:
        ss_pos = ss_pos[mask == 1].long()
    pairs = ss_pair[0] if ss_pair and isinstance(ss_pair[0], list) else ss_pair
    return _apply_constraints(log_probs, ss_pos, pairs, mask, config, apply=True)

# ==============================================================================
# CLI Interface
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('--input', '-i', help='Data root directory path')
    parser.add_argument('--pdb', help='Single RNA PDB file')
    parser.add_argument('--ss', help='Dot-bracket .ss/.txt or scalar-string .npy')
    parser.add_argument('--no-ss', action='store_true', help='Disable SS constraints')
    parser.add_argument('--checkpoint', '-c', required=True, help='Model checkpoint path')
    parser.add_argument('--output', '-o', help='Output JSON file path')
    parser.add_argument('--config', help='Config file (JSON)')
    parser.add_argument('--device', default='auto', help='Device (auto/cuda/cpu)')
    parser.add_argument('--batch_size', type=int, default=1, help='Batch size')
    parser.add_argument('--temperature', type=float, default=0.5,
                       help='Secondary-structure temperature')

    args = parser.parse_args()
    if not args.pdb and not args.input:
        parser.error('one of --pdb or --input is required')
    if args.ss and args.no_ss:
        parser.error('--ss and --no-ss are mutually exclusive')

    # Load config if provided
    config = None
    if args.config:
        config = load_flat_config(args.config, Path(args.config).parent)
    config = {**(config or {}), 'ss_temp': args.temperature}

    # Run
    result = run_rna_sequence_design(
        data_root=args.input,
        checkpoint_path=args.checkpoint,
        output_file=args.output,
        config=config,
        device=args.device,
        batch_size=args.batch_size,
        pdb_file=args.pdb,
        ss_file=args.ss,
        apply_ss_constraints=not args.no_ss,
    )

    print(f"✅ Success: {result.get('output_file', 'Completed')}")
    return result

if __name__ == '__main__':
    main()
