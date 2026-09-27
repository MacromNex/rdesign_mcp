#!/usr/bin/env python3
"""
Use Case 1: RNA Sequence Design from Tertiary Structure

This script demonstrates how to use RDesign to design RNA sequences
that fold into specified tertiary structures. This is the main functionality
of the RDesign framework - hierarchical data-efficient representation learning
for tertiary structure-based RNA design.

Key Features:
- Load pre-trained RDesign model
- Process RNA 3D structure (PDB format)
- Generate RNA sequence candidates
- Evaluate sequence recovery and perplexity
- Apply secondary structure constraints

Requirements:
- RDesign model checkpoint
- PDB file with RNA tertiary structure
- CUDA-capable GPU (recommended)
"""

import os
import sys
import torch
import numpy as np
import argparse
from pathlib import Path

# Add the repo to Python path for imports
repo_path = Path(__file__).parent.parent / "repo" / "RDesign"
sys.path.insert(0, str(repo_path))

try:
    from methods import RDesign
    from API import load_data
    from API.featurizer import featurize_HC
    from utils import set_seed, print_log
    from parser import create_parser
except ImportError as e:
    print(f"Error importing RDesign modules: {e}")
    print("Make sure the RDesign repository is properly installed")
    sys.exit(1)

class RNASequenceDesigner:
    """
    RNA Sequence Designer using RDesign framework
    """

    def __init__(self, model_checkpoint=None, device='auto'):
        """
        Initialize the RNA sequence designer

        Args:
            model_checkpoint (str): Path to pre-trained model checkpoint
            device (str): Computing device ('auto', 'cuda', 'cpu')
        """
        self.device = self._setup_device(device)
        self.model_checkpoint = model_checkpoint
        self.model = None
        self.args = self._setup_default_args()

    def _setup_device(self, device):
        """Setup computing device"""
        if device == 'auto':
            return torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        return torch.device(device)

    def _setup_default_args(self):
        """Setup default arguments for RDesign"""
        parser = argparse.ArgumentParser()

        # Model parameters
        parser.add_argument('--hidden', default=128, type=int)
        parser.add_argument('--k_neighbors', default=30, type=int)
        parser.add_argument('--vocab_size', default=4, type=int)
        parser.add_argument('--num_encoder_layers', default=3, type=int)
        parser.add_argument('--num_decoder_layers', default=3, type=int)
        parser.add_argument('--dropout', default=0.1, type=float)
        parser.add_argument('--smoothing', default=0.1, type=float)
        parser.add_argument('--ss_temp', default=0.5, type=float)

        # Feature parameters
        parser.add_argument('--node_feat_types', default=['angle', 'distance', 'direction'], type=list)
        parser.add_argument('--edge_feat_types', default=['orientation', 'distance', 'direction'], type=list)

        # Other parameters
        parser.add_argument('--seed', default=111, type=int)
        parser.add_argument('--batch_size', default=1, type=int)
        parser.add_argument('--weigth_clu_con', default=0.5, type=float)
        parser.add_argument('--weigth_sam_con', default=0.5, type=float)

        return parser.parse_args([])

    def load_model(self, checkpoint_path=None):
        """
        Load pre-trained RDesign model

        Args:
            checkpoint_path (str): Path to model checkpoint file
        """
        if checkpoint_path is None:
            checkpoint_path = self.model_checkpoint

        if checkpoint_path is None:
            raise ValueError("No model checkpoint specified")

        if not os.path.exists(checkpoint_path):
            raise FileNotFoundError(f"Model checkpoint not found: {checkpoint_path}")

        # Initialize RDesign method
        self.method = RDesign(self.args, self.device, steps_per_epoch=1)

        # Load pre-trained weights
        state_dict = torch.load(checkpoint_path, map_location=self.device)
        self.method.model.load_state_dict(state_dict)
        self.method.model.eval()

        print(f"Loaded RDesign model from: {checkpoint_path}")
        print(f"Model device: {self.device}")

    def design_sequence(self, structure_data, apply_ss_constraints=True):
        """
        Design RNA sequence for given tertiary structure

        Args:
            structure_data: Processed structure data (from featurizer)
            apply_ss_constraints (bool): Whether to apply secondary structure constraints

        Returns:
            dict: Design results including sequence, recovery, perplexity
        """
        if self.method is None:
            raise RuntimeError("Model not loaded. Call load_model() first.")

        with torch.no_grad():
            X, S, mask, lengths, clus, ss_pos, ss_pair, names = structure_data
            X, S, mask, ss_pos = self._to_device((X, S, mask, ss_pos))

            # Get model predictions
            logits, gt_S = self.method.model.sample(X=X, S=S, mask=mask)
            log_probs = torch.log_softmax(logits, dim=-1)

            if apply_ss_constraints:
                log_probs = self._apply_secondary_structure_constraints(
                    log_probs, ss_pos, ss_pair, mask
                )

            # Get predicted sequence
            S_pred = torch.argmax(log_probs, dim=1)

            # Calculate recovery
            recovery = S_pred.eq(gt_S).float().mean().cpu().numpy()

            # Calculate perplexity
            loss = torch.nn.functional.nll_loss(log_probs, gt_S, reduction='mean')
            perplexity = torch.exp(loss).cpu().numpy()

            # Convert to sequence string
            alphabet = 'AUCG'
            sequence = ''.join([alphabet[i] for i in S_pred.cpu().numpy()])
            true_sequence = ''.join([alphabet[i] for i in gt_S.cpu().numpy()])

            return {
                'predicted_sequence': sequence,
                'true_sequence': true_sequence,
                'recovery': float(recovery),
                'perplexity': float(perplexity),
                'length': len(sequence),
                'structure_name': names[0] if names else 'unknown'
            }

    def _apply_secondary_structure_constraints(self, log_probs, ss_pos, ss_pair, mask):
        """Apply secondary structure base pairing constraints"""
        # Secondary structure temperature sharpening
        ss_pos_masked = ss_pos[mask == 1].long()
        log_probs = log_probs.clone()
        log_probs[ss_pos_masked] = log_probs[ss_pos_masked] / self.args.ss_temp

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

    def _to_device(self, tensors):
        """Move tensors to device, handling both numpy arrays and PyTorch tensors"""
        result = []
        for t in tensors:
            if isinstance(t, np.ndarray):
                # Convert numpy array to PyTorch tensor first
                result.append(torch.from_numpy(t).to(self.device))
            else:
                result.append(t.to(self.device))
        return tuple(result)

    def batch_design(self, data_loader, output_file=None):
        """
        Design sequences for multiple structures

        Args:
            data_loader: DataLoader with structure data
            output_file (str): Optional file to save results

        Returns:
            list: List of design results
        """
        results = []

        for batch_idx, batch_data in enumerate(data_loader):
            try:
                result = self.design_sequence(batch_data)
                result['batch_idx'] = batch_idx
                results.append(result)

                print(f"Batch {batch_idx}: {result['structure_name']} "
                      f"Recovery: {result['recovery']:.4f} "
                      f"Perplexity: {result['perplexity']:.4f}")

            except Exception as e:
                print(f"Error processing batch {batch_idx}: {e}")
                continue

        # Save results if requested
        if output_file:
            import json
            with open(output_file, 'w') as f:
                json.dump(results, f, indent=2)
            print(f"Results saved to: {output_file}")

        return results


def main():
    """
    Example usage of RNA sequence designer
    """
    parser = argparse.ArgumentParser(description='RDesign RNA Sequence Design Example')
    parser.add_argument('--checkpoint', type=str, required=True,
                       help='Path to RDesign model checkpoint')
    parser.add_argument('--data_root', type=str, default='./data/RNAsolo/',
                       help='Path to dataset root directory')
    parser.add_argument('--device', type=str, default='auto',
                       help='Computing device (auto/cuda/cpu)')
    parser.add_argument('--output', type=str, default='design_results.json',
                       help='Output file for results')
    parser.add_argument('--batch_size', type=int, default=1,
                       help='Batch size for processing')

    args = parser.parse_args()

    # Set random seed for reproducibility
    set_seed(111)

    print("=== RDesign RNA Sequence Design Example ===")
    print(f"Model checkpoint: {args.checkpoint}")
    print(f"Data root: {args.data_root}")
    print(f"Device: {args.device}")
    print()

    # Initialize designer
    designer = RNASequenceDesigner(model_checkpoint=args.checkpoint, device=args.device)

    # Load pre-trained model
    try:
        designer.load_model()
    except Exception as e:
        print(f"Error loading model: {e}")
        return

    # Load test data
    try:
        # This requires proper data files to be downloaded
        test_loader = load_data(
            batch_size=args.batch_size,
            data_root=args.data_root,
            num_workers=0,
            load_full_data=False  # Only test data
        )
        print(f"Loaded test data with {len(test_loader.dataset)} samples")
    except Exception as e:
        print(f"Error loading data: {e}")
        print("Make sure to download the dataset files from:")
        print("https://github.com/A4Bio/RDesign/releases/tag/data")
        return

    # Run sequence design
    try:
        print("\nRunning RNA sequence design...")
        results = designer.batch_design(test_loader, output_file=args.output)

        # Print summary statistics
        if results:
            recoveries = [r['recovery'] for r in results]
            perplexities = [r['perplexity'] for r in results]

            print(f"\n=== Results Summary ===")
            print(f"Processed {len(results)} structures")
            print(f"Mean Recovery: {np.mean(recoveries):.4f} ± {np.std(recoveries):.4f}")
            print(f"Mean Perplexity: {np.mean(perplexities):.4f} ± {np.std(perplexities):.4f}")
            print(f"Results saved to: {args.output}")
        else:
            print("No results generated")

    except Exception as e:
        print(f"Error during sequence design: {e}")


if __name__ == "__main__":
    main()