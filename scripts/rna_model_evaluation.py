#!/usr/bin/env python3
"""
Script: rna_model_evaluation.py
Description: Comprehensive evaluation of RDesign models with detailed metrics and analysis

Original Use Case: examples/use_case_3_model_evaluation.py
Dependencies Removed: Inlined evaluation functions, lazy-loaded repo modules

Usage:
    python scripts/rna_model_evaluation.py --input <data_root> --checkpoint <model.pth> --output <output_dir>

Example:
    python scripts/rna_model_evaluation.py --input data/RNAsolo/ --checkpoint repo/RDesign/checkpoints/checkpoint.pth --output results/evaluation/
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
from collections import Counter
import numpy as np
import torch

from lib.rdesign_core import default_trusted_root, load_flat_config, safe_load_pickle, safe_torch_load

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
    "alphabet": "AUCG",

    # Evaluation parameters
    "detailed_analysis": True,
    "save_predictions": True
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

def calculate_classification_metrics(predictions: List[int], targets: List[int],
                                   alphabet: str) -> Dict[str, Any]:
    """Calculate detailed classification metrics"""
    from sklearn.metrics import precision_recall_fscore_support, confusion_matrix, accuracy_score

    # Overall accuracy
    accuracy = accuracy_score(targets, predictions)

    # Per-class metrics
    precision, recall, f1, support = precision_recall_fscore_support(
        targets, predictions, average=None, labels=range(len(alphabet))
    )

    # Macro averages
    macro_precision = np.mean(precision)
    macro_recall = np.mean(recall)
    macro_f1 = np.mean(f1)

    # Confusion matrix
    conf_matrix = confusion_matrix(targets, predictions, labels=range(len(alphabet)))

    # Per-nucleotide results
    per_nucleotide = {}
    for i, nucleotide in enumerate(alphabet):
        per_nucleotide[nucleotide] = {
            'precision': float(precision[i]),
            'recall': float(recall[i]),
            'f1_score': float(f1[i]),
            'support': int(support[i])
        }

    return {
        'accuracy': float(accuracy),
        'macro_precision': float(macro_precision),
        'macro_recall': float(macro_recall),
        'macro_f1': float(macro_f1),
        'per_nucleotide': per_nucleotide,
        'confusion_matrix': conf_matrix.tolist()
    }

def generate_evaluation_report(results: Dict[str, Any], output_file: Path) -> None:
    """Generate detailed evaluation report"""
    lines = []
    lines.append("=== RDesign Model Evaluation Report ===")
    lines.append("")

    # Summary metrics
    lines.append("SUMMARY METRICS:")
    lines.append(f"  Total Samples: {results['summary']['num_batches']}")
    lines.append(f"  Total Nucleotides: {results['summary']['total_nucleotides']}")
    lines.append(f"  Mean Recovery: {results['summary']['mean_recovery']:.4f} ± {results['summary']['std_recovery']:.4f}")
    lines.append(f"  Mean Perplexity: {results['summary']['mean_perplexity']:.4f} ± {results['summary']['std_perplexity']:.4f}")
    lines.append(f"  Overall Accuracy: {results['classification']['accuracy']:.4f}")
    lines.append(f"  Macro F1-Score: {results['classification']['macro_f1']:.4f}")
    lines.append("")

    # Per-nucleotide performance
    lines.append("PER-NUCLEOTIDE PERFORMANCE:")
    for nucleotide, metrics in results['classification']['per_nucleotide'].items():
        lines.append(f"  {nucleotide}: F1={metrics['f1_score']:.4f}, "
                    f"Precision={metrics['precision']:.4f}, "
                    f"Recall={metrics['recall']:.4f}, "
                    f"Support={metrics['support']}")
    lines.append("")

    # Model information
    lines.append("MODEL INFORMATION:")
    metadata = results['metadata']
    lines.append(f"  Checkpoint: {metadata['checkpoint']}")
    lines.append(f"  Device: {metadata['device']}")
    lines.append(f"  Data Root: {metadata['data_root']}")
    lines.append("")

    # Configuration
    lines.append("CONFIGURATION:")
    config = metadata['config']
    for key, value in config.items():
        if key not in ['node_feat_types', 'edge_feat_types']:  # Skip complex types
            lines.append(f"  {key}: {value}")

    with open(output_file, 'w') as f:
        f.write('\n'.join(lines))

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

def run_rna_model_evaluation(
    data_root: Union[str, Path],
    checkpoint_path: Union[str, Path],
    output_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    max_files: Optional[int] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Comprehensive evaluation of RDesign model with detailed metrics and analysis.

    Args:
        data_root: Path to dataset root directory
        checkpoint_path: Path to RDesign model checkpoint
        output_dir: Directory to save evaluation results
        config: Configuration dict (uses DEFAULT_CONFIG if not provided)
        **kwargs: Override specific config parameters

    Returns:
        Dict containing:
            - summary: Overall evaluation metrics
            - classification: Detailed classification metrics
            - batch_results: Per-batch detailed results (if enabled)
            - output_dir: Path to output directory (if saved)
            - metadata: Execution metadata

    Example:
        >>> result = run_rna_model_evaluation("data/RNAsolo/", "model.pth", "results/eval/")
        >>> print(f"Recovery: {result['summary']['mean_recovery']:.4f}")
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
    device_name = kwargs.get("device", config.get("device", "auto"))
    if device_name == -1:
        device_name = "cpu"
    device = setup_device(str(device_name))
    set_seed(config['seed'])

    print(f"=== RDesign Model Evaluation ===")
    print(f"Data root: {data_root}")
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

    # Load test data through the same checksum/trust boundary as other tools.
    dataset_file = data_root / "test_data.pt"
    if not dataset_file.is_file():
        raise FileNotFoundError(f"Test dataset not found: {dataset_file}")
    entries = safe_load_pickle(dataset_file, trusted_root=default_trusted_root())
    if max_files is not None:
        if max_files <= 0:
            raise ValueError("max_files must be positive")
        entries = entries[:max_files]
    print(f"Loaded test data with {len(entries)} samples")

    # Evaluation
    alphabet = config['alphabet']
    all_predictions = []
    all_targets = []
    all_recoveries = []
    all_perplexities = []
    all_lengths = []
    batch_results = []

    total_loss = 0.0
    total_samples = 0
    total_nucleotides = 0

    print("Starting model evaluation...")
    with torch.no_grad():
        for batch_idx, entry in enumerate(entries):
            batch_data = featurize_HC([entry])
            X, S, mask, lengths, clus, ss_pos, ss_pair, names = batch_data
            X, S, mask, lengths, clus, ss_pos = to_device((X, S, mask, lengths, clus, ss_pos), device)

            # Forward pass
            logits, S_target, _ = method.model(X, S, mask)
            log_probs = torch.log_softmax(logits, dim=-1)

            # Calculate loss
            token_loss = torch.nn.functional.nll_loss(log_probs, S_target, reduction="none")
            loss = token_loss.mean()
            total_loss += float(token_loss.sum().item())
            total_nucleotides += int(token_loss.numel())
            total_samples += 1

            # Get predictions
            S_pred = torch.argmax(log_probs, dim=-1)

            # Calculate metrics (predictions and targets are already flattened and masked by model)
            pred_seq = S_pred.cpu().numpy()
            target_seq = S_target.cpu().numpy()

            # Recovery for this batch
            recovery = (pred_seq == target_seq).mean()
            all_recoveries.append(recovery)
            all_lengths.append(int(len(target_seq)))

            # Perplexity
            perplexity = torch.exp(loss).cpu().numpy()
            all_perplexities.append(perplexity)

            # Store for overall metrics
            all_predictions.extend(pred_seq.tolist())
            all_targets.extend(target_seq.tolist())

            # Detailed batch results
            if config['detailed_analysis']:
                # Convert predictions to sequences
                pred_sequence = ''.join([alphabet[i] for i in pred_seq])
                true_sequence = ''.join([alphabet[i] for i in target_seq])

                batch_result = {
                    'batch_idx': batch_idx,
                    'name': names[0] if names else f'batch_{batch_idx}',
                    'recovery': float(recovery),
                    'perplexity': float(perplexity),
                    'length': len(pred_sequence),
                    'predicted_sequence': pred_sequence,
                    'true_sequence': true_sequence
                }
                batch_results.append(batch_result)

            print(f"Batch {batch_idx}: Recovery={recovery:.4f}, Perplexity={perplexity:.4f}")

    # Calculate overall metrics
    if all_recoveries:
        token_weights = np.asarray(all_lengths, dtype=np.float64)
        mean_recovery = float(np.average(np.asarray(all_recoveries, dtype=np.float64), weights=token_weights))
    else:
        mean_recovery = float("nan")
    std_recovery = float(np.std(all_recoveries))
    mean_loss = total_loss / total_nucleotides if total_nucleotides else float("nan")
    token_weighted_perplexity = float(np.exp(mean_loss))
    mean_perplexity = token_weighted_perplexity
    std_perplexity = float(np.std(all_perplexities))

    # Classification metrics
    classification_metrics = calculate_classification_metrics(
        all_predictions, all_targets, alphabet
    )

    # Summary
    summary = {
        'num_batches': total_samples,
        'total_nucleotides': len(all_predictions),
        'mean_recovery': mean_recovery,
        'median_recovery': float(np.median(all_recoveries)),
        'official_recovery': float(np.median(all_recoveries)),
        'token_weighted_perplexity': token_weighted_perplexity,
        'official_perplexity': token_weighted_perplexity,
        'std_recovery': std_recovery,
        'mean_perplexity': mean_perplexity,
        'std_perplexity': std_perplexity,
        'mean_loss': mean_loss
    }

    # Prepare output
    output_data = {
        'summary': summary,
        'classification': classification_metrics,
        'batch_results': batch_results if config['detailed_analysis'] else [],
        'metadata': {
            'data_root': str(data_root),
            'checkpoint': str(checkpoint_path),
            'device': str(device),
            'config': config
        }
    }

    # Save output if requested
    output_path = None
    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Save main evaluation results
        evaluation_file = output_path / 'evaluation_results.json'
        with open(evaluation_file, 'w') as f:
            json.dump(output_data, f, indent=2)

        # Save detailed report
        report_file = output_path / 'evaluation_report.txt'
        generate_evaluation_report(output_data, report_file)

        # Save predictions if requested
        if config['save_predictions']:
            predictions_file = output_path / 'predictions.json'
            pred_data = {
                'predictions': all_predictions,
                'targets': all_targets,
                'alphabet': alphabet,
                'batch_results': batch_results if config['detailed_analysis'] else []
            }
            with open(predictions_file, 'w') as f:
                json.dump(pred_data, f, indent=2)

        print(f"\nEvaluation results saved to: {output_path}")

    print(f"\n=== Evaluation Summary ===")
    print(f"Batches processed: {summary['num_batches']}")
    print(f"Total nucleotides: {summary['total_nucleotides']}")
    print(f"Mean Recovery: {summary['mean_recovery']:.4f} ± {summary['std_recovery']:.4f}")
    print(f"Mean Perplexity: {summary['mean_perplexity']:.4f} ± {summary['std_perplexity']:.4f}")
    print(f"Overall Accuracy: {classification_metrics['accuracy']:.4f}")
    print(f"Macro F1-Score: {classification_metrics['macro_f1']:.4f}")

    output_data['output_dir'] = str(output_path) if output_path else None
    return output_data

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
    parser.add_argument('--output', '-o', help='Output directory for evaluation results')
    parser.add_argument('--config', help='Config file (JSON)')
    parser.add_argument('--device', default='auto', help='Device (auto/cuda/cpu)')
    parser.add_argument('--batch_size', type=int, default=1, help='Batch size')
    parser.add_argument('--max_files', type=int, default=None,
                        help='Maximum number of test structures to evaluate')
    parser.add_argument('--detailed_analysis', action='store_true', default=True,
                       help='Perform detailed per-batch analysis')
    parser.add_argument('--save_predictions', action='store_true', default=True,
                       help='Save prediction details')

    args = parser.parse_args()

    # Load config if provided
    config = None
    if args.config:
        config = load_flat_config(args.config, Path(args.config).parent)

    # Run
    result = run_rna_model_evaluation(
        data_root=args.input,
        checkpoint_path=args.checkpoint,
        output_dir=args.output,
        config=config,
        device=args.device,
        batch_size=args.batch_size,
        max_files=args.max_files,
        detailed_analysis=args.detailed_analysis,
        save_predictions=args.save_predictions
    )

    print(f"✅ Success: {result.get('output_dir', 'Completed')}")
    return result

if __name__ == '__main__':
    main()
