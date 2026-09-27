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
        return RDesign, load_data
    except ImportError as e:
        raise ImportError(f"Cannot load RDesign modules. Ensure repo is available: {e}")

# ==============================================================================
# Core Function (main logic extracted from use case)
# ==============================================================================

def run_rna_sequence_design(
    data_root: Union[str, Path],
    checkpoint_path: Union[str, Path],
    output_file: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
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
    data_root = Path(data_root)
    checkpoint_path = Path(checkpoint_path)
    config = {**DEFAULT_CONFIG, **(config or {}), **kwargs}

    # Validation
    if not data_root.exists():
        raise FileNotFoundError(f"Data root not found: {data_root}")
    if not checkpoint_path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    # Setup device and seed
    device = setup_device(kwargs.get('device', 'auto'))
    set_seed(config['seed'])

    print(f"=== RDesign RNA Sequence Design ===")
    print(f"Data root: {data_root}")
    print(f"Checkpoint: {checkpoint_path}")
    print(f"Device: {device}")
    print()

    # Load components
    RDesign, load_data = get_repo_components()

    # Initialize model
    args = create_default_args(config)
    method = RDesign(args, device, steps_per_epoch=1)

    # Load checkpoint
    state_dict = torch.load(checkpoint_path, map_location=device)
    method.model.load_state_dict(state_dict)
    method.model.eval()

    print(f"Model loaded with {sum(p.numel() for p in method.model.parameters()):,} parameters")

    # Load test data
    test_loader = load_data(
        batch_size=config['batch_size'],
        data_root=str(data_root),
        num_workers=0,
        load_full_data=False
    )
    print(f"Loaded test data with {len(test_loader.dataset)} samples")

    # Process sequences
    results = []
    alphabet = config['alphabet']

    with torch.no_grad():
        for batch_idx, batch_data in enumerate(test_loader):
            X, S, mask, lengths, clus, ss_pos, ss_pair, names = batch_data
            X, S, mask, ss_pos = to_device((X, S, mask, ss_pos), device)

            # Get model predictions
            logits, gt_S = method.model.sample(X=X, S=S, mask=mask)
            log_probs = torch.log_softmax(logits, dim=-1)

            # Apply secondary structure constraints
            if config.get('apply_ss_constraints', True):
                log_probs = apply_secondary_structure_constraints(
                    log_probs, ss_pos, ss_pair, mask, config
                )

            # Get predicted sequence
            S_pred = torch.argmax(log_probs, dim=1)

            # Calculate metrics
            recovery = S_pred.eq(gt_S).float().mean().cpu().numpy()
            loss = torch.nn.functional.nll_loss(log_probs, gt_S, reduction='mean')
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
                'length': len(sequence)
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
        'std_recovery': float(np.std(recoveries)),
        'mean_perplexity': float(np.mean(perplexities)),
        'std_perplexity': float(np.std(perplexities))
    }

    # Prepare output
    output_data = {
        'results': results,
        'summary': summary,
        'metadata': {
            'data_root': str(data_root),
            'checkpoint': str(checkpoint_path),
            'device': str(device),
            'config': config
        }
    }

    # Save output if requested
    output_path = None
    if output_file:
        output_path = Path(output_file)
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
    """Apply secondary structure base pairing constraints"""
    # Secondary structure temperature sharpening
    ss_pos_masked = ss_pos[mask == 1].long()
    log_probs = log_probs.clone()
    log_probs[ss_pos_masked] = log_probs[ss_pos_masked] / config['ss_temp']

    # Base pairing constraints
    pre_base_pairs = {0: 1, 1: 0, 2: 3, 3: 2}  # A-U, U-A, C-G, G-C
    pre_great_pairs = ((0, 1), (1, 0), (2, 3), (3, 2))

    S_pred = torch.argmax(log_probs, dim=1)
    pos_probs = log_probs.softmax(-1)

    for pair in ss_pair[0]:
        s_pos_a, s_pos_b = pair
        if s_pos_a is None or s_pos_b is None or s_pos_b >= S_pred.shape[0]:
            continue
        if (S_pred[s_pos_a].item(), S_pred[s_pos_b].item()) in pre_great_pairs:
            continue

        # Enforce base pairing
        if pos_probs[s_pos_a][S_pred[s_pos_a]] > pos_probs[s_pos_b][S_pred[s_pos_b]]:
            S_pred[s_pos_b] = pre_base_pairs[S_pred[s_pos_a].item()]
        elif pos_probs[s_pos_a][S_pred[s_pos_a]] < pos_probs[s_pos_b][S_pred[s_pos_b]]:
            S_pred[s_pos_a] = pre_base_pairs[S_pred[s_pos_b].item()]

    return log_probs

# ==============================================================================
# CLI Interface
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('--input', '-i', required=True, help='Data root directory path')
    parser.add_argument('--checkpoint', '-c', required=True, help='Model checkpoint path')
    parser.add_argument('--output', '-o', help='Output JSON file path')
    parser.add_argument('--config', help='Config file (JSON)')
    parser.add_argument('--device', default='auto', help='Device (auto/cuda/cpu)')
    parser.add_argument('--batch_size', type=int, default=1, help='Batch size')
    parser.add_argument('--apply_ss_constraints', action='store_true', default=True,
                       help='Apply secondary structure constraints')

    args = parser.parse_args()

    # Load config if provided
    config = None
    if args.config:
        with open(args.config) as f:
            config = json.load(f)

    # Run
    result = run_rna_sequence_design(
        data_root=args.input,
        checkpoint_path=args.checkpoint,
        output_file=args.output,
        config=config,
        device=args.device,
        batch_size=args.batch_size,
        apply_ss_constraints=args.apply_ss_constraints
    )

    print(f"✅ Success: {result.get('output_file', 'Completed')}")
    return result

if __name__ == '__main__':
    main()