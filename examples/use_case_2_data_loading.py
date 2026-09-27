#!/usr/bin/env python3
"""
Use Case 2: RNA Structure Data Loading and Processing

This script demonstrates how to load and process different RNA structure datasets
supported by RDesign, including RNAsolo, RFAM, and RNA-Puzzles datasets.

Key Features:
- Load RNAsolo dataset (main training data)
- Process RNA-Puzzles dataset
- Handle PDB structure files
- Extract structural features
- Visualize data statistics

Datasets Supported:
- RNAsolo: Curated RNA structures for training
- RNA-Puzzles: Challenge dataset for RNA structure prediction
- RFAM: RNA family database structures
- Custom PDB files

Requirements:
- Downloaded dataset files (.pt format)
- Python 3.9 environment with RDesign dependencies
"""

import os
import sys
import pickle
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from collections import defaultdict, Counter

# Add the repo to Python path for imports
repo_path = Path(__file__).parent.parent / "repo" / "RDesign"
sys.path.insert(0, str(repo_path))

try:
    from API.rpuzzles_dataset import RPuzzlesDataset
    from API.aug_dataset import AugDataset
    from API.dataloader import load_data
    from API.featurizer import featurize_HC
    from utils import print_log
except ImportError as e:
    print(f"Error importing RDesign modules: {e}")
    print("Make sure the RDesign repository is properly installed")
    sys.exit(1)

class RNADataLoader:
    """
    RNA Structure Data Loader for RDesign
    """

    def __init__(self, data_root="./data/RNAsolo/"):
        """
        Initialize RNA data loader

        Args:
            data_root (str): Root directory containing dataset files
        """
        self.data_root = Path(data_root)
        self.datasets = {}
        self.statistics = {}

    def load_rnasolo_dataset(self, mode='train'):
        """
        Load RNAsolo dataset (main training dataset)

        Args:
            mode (str): Dataset mode ('train', 'val', 'test')

        Returns:
            list: Dataset entries with structure and sequence information
        """
        dataset_file = self.data_root / f"{mode}_data.pt"

        if not dataset_file.exists():
            raise FileNotFoundError(f"Dataset file not found: {dataset_file}")

        print(f"Loading RNAsolo {mode} dataset from: {dataset_file}")

        with open(dataset_file, 'rb') as f:
            data = pickle.load(f)

        print(f"Loaded {len(data)} structures")
        self.datasets[f'rnasolo_{mode}'] = data

        # Extract sample structure for inspection
        if len(data) > 0:
            sample = data[0]
            print(f"\nSample structure keys: {list(sample.keys())}")
            if 'seq' in sample:
                print(f"Sample sequence length: {len(sample['seq'])}")
                print(f"Sample sequence: {sample['seq'][:50]}...")

        return data

    def load_rpuzzles_dataset(self, dataset_path):
        """
        Load RNA-Puzzles dataset

        Args:
            dataset_path (str): Path to RNA-Puzzles .pt file

        Returns:
            RPuzzlesDataset: RNA-Puzzles dataset object
        """
        if not os.path.exists(dataset_path):
            raise FileNotFoundError(f"RNA-Puzzles dataset not found: {dataset_path}")

        print(f"Loading RNA-Puzzles dataset from: {dataset_path}")

        dataset = RPuzzlesDataset(dataset_path)
        self.datasets['rpuzzles'] = dataset

        print(f"Loaded {len(dataset)} RNA-Puzzles structures")

        # Show sample data
        if len(dataset) > 0:
            sample = dataset[0]
            print(f"Sample structure keys: {list(sample.keys())}")

        return dataset

    def load_custom_pdb_dataset(self, pdb_files):
        """
        Load custom PDB files

        Args:
            pdb_files (list): List of PDB file paths

        Returns:
            list: Processed PDB data
        """
        pdb_data = []

        for pdb_file in pdb_files:
            if not os.path.exists(pdb_file):
                print(f"Warning: PDB file not found: {pdb_file}")
                continue

            # Basic PDB parsing (simplified)
            structure_info = self._parse_pdb_file(pdb_file)
            if structure_info:
                pdb_data.append(structure_info)

        self.datasets['custom_pdb'] = pdb_data
        print(f"Loaded {len(pdb_data)} custom PDB structures")

        return pdb_data

    def _parse_pdb_file(self, pdb_file):
        """
        Simple PDB file parser for RNA structures

        Args:
            pdb_file (str): Path to PDB file

        Returns:
            dict: Basic structure information
        """
        try:
            with open(pdb_file, 'r') as f:
                lines = f.readlines()

            atoms = []
            sequence = []

            for line in lines:
                if line.startswith('ATOM') and line[12:16].strip() in ['P', "C1'", 'N1', 'N9']:
                    # Extract basic atom information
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

            # Convert 3-letter codes to single letters
            rna_map = {'ADE': 'A', 'URA': 'U', 'GUA': 'G', 'CYT': 'C',
                      'A': 'A', 'U': 'U', 'G': 'G', 'C': 'C'}

            sequence = ''.join([rna_map.get(res[2], 'N') for res in residues])

            return {
                'file_name': os.path.basename(pdb_file),
                'atoms': atoms,
                'sequence': sequence,
                'length': len(sequence),
                'num_atoms': len(atoms)
            }

        except Exception as e:
            print(f"Error parsing PDB file {pdb_file}: {e}")
            return None

    def analyze_dataset_statistics(self, dataset_name):
        """
        Analyze and compute statistics for a dataset

        Args:
            dataset_name (str): Name of dataset to analyze

        Returns:
            dict: Dataset statistics
        """
        if dataset_name not in self.datasets:
            raise ValueError(f"Dataset {dataset_name} not loaded")

        data = self.datasets[dataset_name]
        stats = {}

        if isinstance(data, list):
            # Handle list-based datasets (RNAsolo, custom PDB)
            sequences = []
            lengths = []

            for item in data:
                if 'seq' in item:
                    seq = item['seq']
                elif 'sequence' in item:
                    seq = item['sequence']
                else:
                    continue

                sequences.append(seq)
                lengths.append(len(seq))

            stats = {
                'num_structures': len(data),
                'num_sequences': len(sequences),
                'sequence_lengths': {
                    'mean': np.mean(lengths) if lengths else 0,
                    'std': np.std(lengths) if lengths else 0,
                    'min': min(lengths) if lengths else 0,
                    'max': max(lengths) if lengths else 0,
                    'median': np.median(lengths) if lengths else 0
                },
                'nucleotide_composition': self._analyze_nucleotide_composition(sequences)
            }

        elif hasattr(data, '__len__'):
            # Handle dataset objects (RPuzzlesDataset)
            sequences = []
            lengths = []

            for i in range(min(len(data), 1000)):  # Sample first 1000 for efficiency
                try:
                    item = data[i]
                    if 'seq' in item:
                        seq = item['seq']
                        sequences.append(seq)
                        lengths.append(len(seq))
                except:
                    continue

            stats = {
                'num_structures': len(data),
                'num_sequences': len(sequences),
                'sequence_lengths': {
                    'mean': np.mean(lengths) if lengths else 0,
                    'std': np.std(lengths) if lengths else 0,
                    'min': min(lengths) if lengths else 0,
                    'max': max(lengths) if lengths else 0,
                    'median': np.median(lengths) if lengths else 0
                },
                'nucleotide_composition': self._analyze_nucleotide_composition(sequences)
            }

        self.statistics[dataset_name] = stats
        return stats

    def _analyze_nucleotide_composition(self, sequences):
        """
        Analyze nucleotide composition across sequences

        Args:
            sequences (list): List of RNA sequences

        Returns:
            dict: Nucleotide composition statistics
        """
        nucleotide_counts = Counter()
        total_nucleotides = 0

        for seq in sequences:
            for nucleotide in seq:
                if nucleotide in 'AUCG':
                    nucleotide_counts[nucleotide] += 1
                    total_nucleotides += 1

        if total_nucleotides == 0:
            return {}

        composition = {}
        for nucleotide in 'AUCG':
            composition[nucleotide] = nucleotide_counts[nucleotide] / total_nucleotides

        return composition

    def create_dataloader(self, dataset_name, batch_size=32, shuffle=True, num_workers=0):
        """
        Create PyTorch DataLoader for a dataset

        Args:
            dataset_name (str): Name of dataset
            batch_size (int): Batch size
            shuffle (bool): Whether to shuffle data
            num_workers (int): Number of worker processes

        Returns:
            DataLoader: PyTorch DataLoader object
        """
        if 'rnasolo' in dataset_name:
            # Use RDesign's data loading system for RNAsolo
            mode = dataset_name.split('_')[-1]  # Extract mode (train/val/test)

            if mode == 'train':
                train_loader, valid_loader, test_loader = load_data(
                    batch_size=batch_size,
                    data_root=str(self.data_root),
                    num_workers=num_workers
                )
                return train_loader
            elif mode == 'val':
                train_loader, valid_loader, test_loader = load_data(
                    batch_size=batch_size,
                    data_root=str(self.data_root),
                    num_workers=num_workers
                )
                return valid_loader
            elif mode == 'test':
                test_loader = load_data(
                    batch_size=batch_size,
                    data_root=str(self.data_root),
                    num_workers=num_workers,
                    load_full_data=False
                )
                return test_loader

        else:
            print(f"Custom DataLoader creation not implemented for {dataset_name}")
            return None

    def visualize_statistics(self, dataset_name, save_path=None):
        """
        Create visualizations of dataset statistics

        Args:
            dataset_name (str): Name of dataset to visualize
            save_path (str): Optional path to save plots
        """
        if dataset_name not in self.statistics:
            self.analyze_dataset_statistics(dataset_name)

        stats = self.statistics[dataset_name]

        # Create subplots
        fig, axes = plt.subplots(2, 2, figsize=(12, 10))
        fig.suptitle(f'Dataset Statistics: {dataset_name}', fontsize=16)

        # Sequence length histogram
        if dataset_name in self.datasets:
            data = self.datasets[dataset_name]
            lengths = []

            if isinstance(data, list):
                for item in data:
                    if 'seq' in item:
                        lengths.append(len(item['seq']))
                    elif 'sequence' in item:
                        lengths.append(len(item['sequence']))

            if lengths:
                axes[0, 0].hist(lengths, bins=30, alpha=0.7, edgecolor='black')
                axes[0, 0].set_title('Sequence Length Distribution')
                axes[0, 0].set_xlabel('Sequence Length')
                axes[0, 0].set_ylabel('Frequency')

        # Nucleotide composition
        if 'nucleotide_composition' in stats:
            comp = stats['nucleotide_composition']
            if comp:
                nucleotides = list(comp.keys())
                frequencies = list(comp.values())

                axes[0, 1].bar(nucleotides, frequencies, alpha=0.7)
                axes[0, 1].set_title('Nucleotide Composition')
                axes[0, 1].set_xlabel('Nucleotide')
                axes[0, 1].set_ylabel('Frequency')

        # Summary statistics table
        axes[1, 0].axis('tight')
        axes[1, 0].axis('off')

        summary_data = [
            ['Number of Structures', stats['num_structures']],
            ['Mean Length', f"{stats['sequence_lengths']['mean']:.1f}"],
            ['Std Length', f"{stats['sequence_lengths']['std']:.1f}"],
            ['Min Length', stats['sequence_lengths']['min']],
            ['Max Length', stats['sequence_lengths']['max']]
        ]

        table = axes[1, 0].table(cellText=summary_data, cellLoc='center', loc='center')
        table.auto_set_font_size(False)
        table.set_fontsize(10)
        table.scale(1.2, 1.5)
        axes[1, 0].set_title('Summary Statistics')

        # Dataset info
        axes[1, 1].axis('tight')
        axes[1, 1].axis('off')

        info_text = f"""
Dataset: {dataset_name}
Total Structures: {stats['num_structures']}
Average Length: {stats['sequence_lengths']['mean']:.1f} ± {stats['sequence_lengths']['std']:.1f}
Length Range: {stats['sequence_lengths']['min']} - {stats['sequence_lengths']['max']}
"""

        axes[1, 1].text(0.1, 0.5, info_text, fontsize=12, verticalalignment='center',
                        bbox=dict(boxstyle="round,pad=0.3", facecolor="lightgray"))

        plt.tight_layout()

        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Plot saved to: {save_path}")

        plt.show()

    def print_dataset_summary(self):
        """Print summary of all loaded datasets"""
        print("=== RNA Dataset Summary ===")
        print(f"Data root: {self.data_root}")
        print(f"Loaded datasets: {list(self.datasets.keys())}")
        print()

        for dataset_name in self.datasets:
            if dataset_name in self.statistics:
                stats = self.statistics[dataset_name]
                print(f"{dataset_name.upper()}:")
                print(f"  Structures: {stats['num_structures']}")
                print(f"  Avg length: {stats['sequence_lengths']['mean']:.1f}")
                print(f"  Length range: {stats['sequence_lengths']['min']}-{stats['sequence_lengths']['max']}")
                if stats['nucleotide_composition']:
                    comp_str = ', '.join([f"{k}: {v:.3f}"
                                        for k, v in stats['nucleotide_composition'].items()])
                    print(f"  Composition: {comp_str}")
                print()


def main():
    """
    Example usage of RNA data loading
    """
    import argparse

    parser = argparse.ArgumentParser(description='RDesign Data Loading Example')
    parser.add_argument('--data_root', type=str, default='./data/RNAsolo/',
                       help='Path to RNAsolo dataset directory')
    parser.add_argument('--rpuzzles_data', type=str,
                       help='Path to RNA-Puzzles dataset file')
    parser.add_argument('--pdb_files', type=str, nargs='*',
                       help='List of PDB files to load')
    parser.add_argument('--visualize', action='store_true',
                       help='Create visualization plots')
    parser.add_argument('--output_dir', type=str, default='./data_analysis',
                       help='Output directory for plots and analysis')

    args = parser.parse_args()

    print("=== RDesign Data Loading Example ===")
    print(f"Data root: {args.data_root}")
    print()

    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)

    # Initialize data loader
    loader = RNADataLoader(data_root=args.data_root)

    # Load RNAsolo datasets
    for mode in ['train', 'val', 'test']:
        try:
            data = loader.load_rnasolo_dataset(mode=mode)
            stats = loader.analyze_dataset_statistics(f'rnasolo_{mode}')

            if args.visualize:
                plot_path = os.path.join(args.output_dir, f'rnasolo_{mode}_stats.png')
                loader.visualize_statistics(f'rnasolo_{mode}', save_path=plot_path)

        except FileNotFoundError as e:
            print(f"Could not load {mode} dataset: {e}")
            print("Download dataset from: https://github.com/A4Bio/RDesign/releases/tag/data")

    # Load RNA-Puzzles dataset if provided
    if args.rpuzzles_data:
        try:
            rpuzzles = loader.load_rpuzzles_dataset(args.rpuzzles_data)
            stats = loader.analyze_dataset_statistics('rpuzzles')

            if args.visualize:
                plot_path = os.path.join(args.output_dir, 'rpuzzles_stats.png')
                loader.visualize_statistics('rpuzzles', save_path=plot_path)

        except Exception as e:
            print(f"Error loading RNA-Puzzles dataset: {e}")

    # Load custom PDB files if provided
    if args.pdb_files:
        try:
            pdb_data = loader.load_custom_pdb_dataset(args.pdb_files)
            if pdb_data:
                stats = loader.analyze_dataset_statistics('custom_pdb')

                if args.visualize:
                    plot_path = os.path.join(args.output_dir, 'custom_pdb_stats.png')
                    loader.visualize_statistics('custom_pdb', save_path=plot_path)
        except Exception as e:
            print(f"Error loading custom PDB files: {e}")

    # Print comprehensive summary
    loader.print_dataset_summary()

    # Test DataLoader creation
    try:
        test_loader = loader.create_dataloader('rnasolo_test', batch_size=4)
        if test_loader:
            print(f"Created test DataLoader with {len(test_loader)} batches")

            # Show one batch example
            for batch_idx, batch in enumerate(test_loader):
                print(f"Batch {batch_idx} structure:")
                X, S, mask, lengths, clus, ss_pos, ss_pair, names = batch
                print(f"  Batch size: {X.shape[0]}")
                print(f"  Sequence lengths: {lengths}")
                print(f"  Sample names: {names}")
                break

    except Exception as e:
        print(f"Could not create DataLoader: {e}")

    print(f"\nAnalysis complete. Results saved to: {args.output_dir}")


if __name__ == "__main__":
    main()