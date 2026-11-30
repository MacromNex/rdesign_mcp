#!/usr/bin/env python3
"""
Script: rna_data_loading.py
Description: Load and analyze RNA structure datasets with comprehensive statistics

Original Use Case: examples/use_case_2_data_loading.py
Dependencies Removed: Inlined data processing, simplified plotting

Usage:
    python scripts/rna_data_loading.py --input <data_root> --output <output_dir>

Example:
    python scripts/rna_data_loading.py --input data/RNAsolo/ --output results/data_analysis/
"""

# ==============================================================================
# Minimal Imports (only essential packages)
# ==============================================================================
import argparse
import json
import os
from pathlib import Path
from typing import Union, Optional, Dict, Any, List
from collections import Counter
import numpy as np

from lib.rdesign_core import default_trusted_root, load_flat_config, safe_load_pickle

# ==============================================================================
# Configuration (extracted from use case)
# ==============================================================================
DEFAULT_CONFIG = {
    "supported_modes": ["train", "val", "test"],
    "rna_nucleotides": "AUCG",
    "rna_map": {
        'ADE': 'A', 'URA': 'U', 'GUA': 'G', 'CYT': 'C',
        'A': 'A', 'U': 'U', 'G': 'G', 'C': 'C'
    },
    "required_atoms": ['P', "C1'", 'N1', 'N9'],
    "max_analysis_samples": 1000
}

# ==============================================================================
# Inlined Utility Functions (simplified from repo)
# ==============================================================================

def parse_pdb_file(pdb_file: Path) -> Optional[Dict[str, Any]]:
    """
    Simple PDB file parser for RNA structures. Inlined from use case.

    Args:
        pdb_file: Path to PDB file

    Returns:
        Dict with basic structure information
    """
    try:
        with open(pdb_file, 'r') as f:
            lines = f.readlines()

        atoms = []
        for line in lines:
            if line.startswith('ATOM') and line[12:16].strip() in DEFAULT_CONFIG["required_atoms"]:
                atom_info = {
                    'atom_type': line[12:16].strip(),
                    'residue': line[17:20].strip(),
                    'chain': line[21].strip(),
                    'residue_num': int(line[22:26].strip()),
                    'x': float(line[30:38].strip()),
                    'y': float(line[38:46].strip()),
                    'z': float(line[46:54].strip())
                }
                atoms.append(atom_info)

        # Extract sequence from residue information
        residues = sorted(set((atom['chain'], atom['residue_num'], atom['residue'])
                            for atom in atoms))

        rna_map = DEFAULT_CONFIG["rna_map"]
        sequence = ''.join([rna_map.get(res[2], 'N') for res in residues])

        return {
            'file_name': pdb_file.name,
            'atoms': atoms,
            'sequence': sequence,
            'length': len(sequence),
            'num_atoms': len(atoms)
        }

    except Exception as e:
        print(f"Error parsing PDB file {pdb_file}: {e}")
        return None

def analyze_nucleotide_composition(sequences: List[str]) -> Dict[str, float]:
    """
    Analyze nucleotide composition across sequences. Inlined from use case.
    """
    nucleotide_counts = Counter()
    total_nucleotides = 0

    for seq in sequences:
        for nucleotide in seq:
            if nucleotide in DEFAULT_CONFIG["rna_nucleotides"]:
                nucleotide_counts[nucleotide] += 1
                total_nucleotides += 1

    if total_nucleotides == 0:
        return {}

    composition = {}
    for nucleotide in DEFAULT_CONFIG["rna_nucleotides"]:
        composition[nucleotide] = nucleotide_counts[nucleotide] / total_nucleotides

    return composition

def calculate_sequence_statistics(sequences: List[str]) -> Dict[str, Any]:
    """Calculate comprehensive sequence statistics"""
    if not sequences:
        return {}

    lengths = [len(seq) for seq in sequences]

    return {
        'count': len(sequences),
        'length_stats': {
            'mean': float(np.mean(lengths)),
            'std': float(np.std(lengths)),
            'min': int(min(lengths)),
            'max': int(max(lengths)),
            'median': float(np.median(lengths))
        },
        'nucleotide_composition': analyze_nucleotide_composition(sequences)
    }

# ==============================================================================
# Lazy-loaded Repo Functions (minimal wrapper)
# ==============================================================================

def get_dataloader_components():
    """Lazy load repo data loading components."""
    import sys
    repo_path = Path(__file__).parent.parent / "repo" / "RDesign"
    sys.path.insert(0, str(repo_path))

    try:
        from API.dataloader import load_data
        from API.rpuzzles_dataset import RPuzzlesDataset
        return load_data, RPuzzlesDataset
    except ImportError as e:
        print(f"Warning: Cannot load RDesign data components: {e}")
        return None, None

# ==============================================================================
# Core Function (main logic extracted from use case)
# ==============================================================================

def run_rna_data_loading(
    data_root: Union[str, Path],
    output_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Load and analyze RNA structure datasets with comprehensive statistics.

    Args:
        data_root: Path to dataset root directory
        output_dir: Directory to save analysis results
        config: Configuration dict (uses DEFAULT_CONFIG if not provided)
        **kwargs: Override specific config parameters

    Returns:
        Dict containing:
            - datasets: Analysis results for each dataset
            - summary: Overall summary statistics
            - output_dir: Path to output directory (if saved)
            - metadata: Execution metadata

    Example:
        >>> result = run_rna_data_loading("data/RNAsolo/", "results/analysis/")
        >>> print(f"Analyzed {len(result['datasets'])} datasets")
    """
    # Setup
    data_root = Path(data_root)
    config = {**DEFAULT_CONFIG, **(config or {}), **kwargs}

    if not data_root.exists():
        raise FileNotFoundError(f"Data root not found: {data_root}")

    print(f"=== RDesign Data Loading Analysis ===")
    print(f"Data root: {data_root}")
    print()

    datasets_analysis = {}

    # Load RNAsolo datasets
    for mode in config["supported_modes"]:
        dataset_file = data_root / f"{mode}_data.pt"

        if dataset_file.exists():
            print(f"Loading RNAsolo {mode} dataset...")

            try:
                data = safe_load_pickle(dataset_file, trusted_root=default_trusted_root())
                limit = config.get("max_analysis_samples")
                if limit is not None and int(limit) > 0:
                    data = data[: int(limit)]

                print(f"  Found {len(data)} structures")

                # Extract sequences for analysis
                sequences = []
                for item in data:
                    if 'seq' in item:
                        sequences.append(item['seq'])

                # Calculate statistics
                stats = calculate_sequence_statistics(sequences)
                stats['dataset_file'] = str(dataset_file)
                stats['dataset_type'] = 'rnasolo'

                # Sample structure info
                if data:
                    sample = data[0]
                    stats['sample_keys'] = list(sample.keys())
                    if 'seq' in sample:
                        stats['sample_sequence'] = sample['seq'][:50] + "..." if len(sample['seq']) > 50 else sample['seq']

                datasets_analysis[f'rnasolo_{mode}'] = stats
                print(f"  Mean length: {stats['length_stats']['mean']:.1f}")
                print(f"  Length range: {stats['length_stats']['min']}-{stats['length_stats']['max']}")

            except Exception as e:
                print(f"  Error loading {mode} dataset: {e}")
        else:
            print(f"RNAsolo {mode} dataset not found: {dataset_file}")

    # Try to load with RDesign's data loader (if available)
    load_data, _ = get_dataloader_components()
    if load_data:
        try:
            print("\nTesting RDesign DataLoader...")
            test_loader = load_data(
                batch_size=4,
                data_root=str(data_root),
                num_workers=0,
                load_full_data=False
            )

            dataloader_info = {
                'num_batches': len(test_loader),
                'dataset_size': len(test_loader.dataset) if hasattr(test_loader, 'dataset') else 'unknown',
                'featurizer_available': hasattr(test_loader, 'featurizer')
            }

            # Sample one batch to get structure
            try:
                for batch_idx, batch in enumerate(test_loader):
                    if isinstance(batch, (list, tuple)) and len(batch) >= 8:
                        X, S, mask, lengths, clus, ss_pos, ss_pair, names = batch
                        dataloader_info['batch_structure'] = {
                            'X_shape': list(X.shape) if hasattr(X, 'shape') else str(type(X)),
                            'S_shape': list(S.shape) if hasattr(S, 'shape') else str(type(S)),
                            'batch_size': X.shape[0] if hasattr(X, 'shape') else 'unknown',
                            'sequence_lengths': lengths.tolist() if hasattr(lengths, 'tolist') else str(lengths),
                            'sample_names': names
                        }
                    break

            except Exception as e:
                dataloader_info['batch_sample_error'] = str(e)

            datasets_analysis['dataloader_test'] = dataloader_info
            print(f"  DataLoader created with {dataloader_info['num_batches']} batches")

        except Exception as e:
            print(f"  Could not create DataLoader: {e}")

    # Load custom PDB files if any exist
    pdb_files = list(data_root.glob("*.pdb"))
    if pdb_files:
        print(f"\nFound {len(pdb_files)} PDB files, analyzing...")

        pdb_data = []
        pdb_limit = config.get("max_analysis_samples")
        pdb_limit = min(10, int(pdb_limit)) if pdb_limit else 10
        for pdb_file in pdb_files[:pdb_limit]:
            structure_info = parse_pdb_file(pdb_file)
            if structure_info:
                pdb_data.append(structure_info)

        if len(pdb_data) > 10:
            pdb_data = pdb_data[:10]

        if pdb_data:
            sequences = [item['sequence'] for item in pdb_data]
            pdb_stats = calculate_sequence_statistics(sequences)
            pdb_stats['dataset_type'] = 'custom_pdb'
            pdb_stats['num_files'] = len(pdb_data)
            pdb_stats['files_analyzed'] = [item['file_name'] for item in pdb_data]

            datasets_analysis['custom_pdb'] = pdb_stats
            print(f"  Analyzed {len(pdb_data)} PDB structures")

    # Generate overall summary
    total_structures = sum(
        stats.get('count', 0) for stats in datasets_analysis.values()
        if 'count' in stats
    )

    summary = {
        'total_datasets': len(datasets_analysis),
        'total_structures': total_structures,
        'datasets_found': list(datasets_analysis.keys()),
        'data_root': str(data_root)
    }

    # Prepare output
    output_data = {
        'datasets': datasets_analysis,
        'summary': summary,
        'metadata': {
            'data_root': str(data_root),
            'config': config
        }
    }

    # Save output if requested
    output_path = None
    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Save main analysis
        analysis_file = output_path / 'data_analysis.json'
        with open(analysis_file, 'w') as f:
            json.dump(output_data, f, indent=2)

        # Save summary report
        report_file = output_path / 'analysis_report.txt'
        with open(report_file, 'w') as f:
            f.write("=== RNA Dataset Analysis Report ===\n\n")
            f.write(f"Data Root: {data_root}\n")
            f.write(f"Total Datasets: {summary['total_datasets']}\n")
            f.write(f"Total Structures: {summary['total_structures']}\n\n")

            for dataset_name, stats in datasets_analysis.items():
                f.write(f"Dataset: {dataset_name.upper()}\n")
                f.write(f"  Type: {stats.get('dataset_type', 'unknown')}\n")

                if 'count' in stats:
                    f.write(f"  Structures: {stats['count']}\n")
                    f.write(f"  Avg Length: {stats['length_stats']['mean']:.1f}\n")
                    f.write(f"  Length Range: {stats['length_stats']['min']}-{stats['length_stats']['max']}\n")

                    if stats['nucleotide_composition']:
                        comp_str = ', '.join([f"{k}: {v:.3f}"
                                            for k, v in stats['nucleotide_composition'].items()])
                        f.write(f"  Composition: {comp_str}\n")

                f.write("\n")

        print(f"\nAnalysis saved to: {output_path}")

    print(f"\n=== Summary ===")
    print(f"Datasets analyzed: {summary['total_datasets']}")
    print(f"Total structures: {summary['total_structures']}")
    print(f"Datasets found: {', '.join(summary['datasets_found'])}")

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
    parser.add_argument('--input', '-i', required=True, help='Dataset root directory path')
    parser.add_argument('--output', '-o', help='Output directory for analysis results')
    parser.add_argument('--config', help='Config file (JSON)')
    parser.add_argument('--max_samples', type=int, default=1000,
                       help='Maximum samples to analyze for efficiency')

    args = parser.parse_args()

    # Load config if provided
    config = None
    if args.config:
        config = load_flat_config(args.config, Path(args.config).parent)

    # Run
    result = run_rna_data_loading(
        data_root=args.input,
        output_dir=args.output,
        config=config,
        max_analysis_samples=args.max_samples
    )

    print(f"✅ Success: {result.get('output_dir', 'Completed')}")
    return result

if __name__ == '__main__':
    main()
