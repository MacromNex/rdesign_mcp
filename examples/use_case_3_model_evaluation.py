#!/usr/bin/env python3
"""
Use Case 3: Model Evaluation and Analysis

This script demonstrates how to evaluate a trained RDesign model,
analyze prediction quality, and generate comprehensive performance reports.

Key Features:
- Load pre-trained RDesign model
- Evaluate on test dataset
- Calculate recovery rates and perplexity
- Generate per-nucleotide analysis
- Create detailed performance reports
- Visualize prediction results

Evaluation Metrics:
- Sequence Recovery: Percentage of correctly predicted nucleotides
- Perplexity: Model uncertainty (lower is better)
- Per-nucleotide accuracy: A, U, C, G individual performance
- Macro F1 score: Balanced performance across nucleotides
- Secondary structure constraint satisfaction

Requirements:
- Pre-trained RDesign model checkpoint
- Test dataset (.pt files)
- CUDA-capable GPU (recommended)
"""

import os
import sys
import json
import torch
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from collections import defaultdict, Counter
from sklearn.metrics import precision_recall_fscore_support, confusion_matrix
from sklearn.metrics import classification_report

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

class ModelEvaluator:
    """
    RDesign Model Evaluation and Analysis
    """

    def __init__(self, model_checkpoint, device='auto'):
        """
        Initialize model evaluator

        Args:
            model_checkpoint (str): Path to pre-trained model checkpoint
            device (str): Computing device ('auto', 'cuda', 'cpu')
        """
        self.device = self._setup_device(device)
        self.model_checkpoint = model_checkpoint
        self.model = None
        self.args = self._setup_default_args()
        self.results = {}

        # RNA alphabet
        self.alphabet = 'AUCG'
        self.nucleotide_to_idx = {nt: i for i, nt in enumerate(self.alphabet)}
        self.idx_to_nucleotide = {i: nt for i, nt in enumerate(self.alphabet)}

    def _setup_device(self, device):
        """Setup computing device"""
        if device == 'auto':
            return torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        return torch.device(device)

    def _setup_default_args(self):
        """Setup default arguments for RDesign"""
        import argparse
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
        parser.add_argument('--weigth_clu_con', default=0.5, type=float)
        parser.add_argument('--weigth_sam_con', default=0.5, type=float)

        return parser.parse_args([])

    def load_model(self):
        """Load pre-trained RDesign model"""
        if not os.path.exists(self.model_checkpoint):
            raise FileNotFoundError(f"Model checkpoint not found: {self.model_checkpoint}")

        print(f"Loading RDesign model from: {self.model_checkpoint}")

        # Initialize RDesign method
        self.method = RDesign(self.args, self.device, steps_per_epoch=1)

        # Load pre-trained weights
        state_dict = torch.load(self.model_checkpoint, map_location=self.device)
        self.method.model.load_state_dict(state_dict)
        self.method.model.eval()

        print(f"Model loaded successfully on device: {self.device}")
        print(f"Model parameters: {sum(p.numel() for p in self.method.model.parameters()):,}")

    def evaluate_model(self, data_loader, detailed_analysis=True):
        """
        Comprehensive model evaluation

        Args:
            data_loader: PyTorch DataLoader with test data
            detailed_analysis (bool): Whether to perform detailed per-sample analysis

        Returns:
            dict: Comprehensive evaluation results
        """
        if self.method is None:
            raise RuntimeError("Model not loaded. Call load_model() first.")

        print("Starting model evaluation...")

        # Initialize result collectors
        all_predictions = []
        all_targets = []
        all_recoveries = []
        all_perplexities = []
        detailed_results = []

        total_loss = 0.0
        total_samples = 0

        self.method.model.eval()

        with torch.no_grad():
            for batch_idx, batch_data in enumerate(data_loader):
                X, S, mask, lengths, clus, ss_pos, ss_pair, names = batch_data
                X, S, mask, lengths, clus, ss_pos = self._to_device((X, S, mask, lengths, clus, ss_pos))

                # Forward pass
                logits, S_target, _ = self.method.model(X, S, mask)
                log_probs = torch.log_softmax(logits, dim=-1)

                # Calculate loss
                loss = torch.nn.functional.nll_loss(log_probs, S_target, reduction='mean')
                total_loss += loss.item()
                total_samples += 1

                # Get predictions
                S_pred = torch.argmax(log_probs, dim=-1)

                # Calculate per-sample metrics
                # The predictions and targets are already flattened and masked by the model
                pred_seq = S_pred.cpu().numpy()
                target_seq = S_target.cpu().numpy()

                # Calculate recovery for this batch (no additional masking needed)
                recovery = (pred_seq == target_seq).mean()
                all_recoveries.append(recovery)

                # Calculate perplexity
                sample_loss = torch.nn.functional.nll_loss(
                    log_probs, S_target, reduction='mean'
                )
                perplexity = torch.exp(sample_loss).cpu().numpy()
                all_perplexities.append(perplexity)

                # Store for overall metrics
                all_predictions.extend(pred_seq.tolist())
                all_targets.extend(target_seq.tolist())

                # Detailed analysis
                if detailed_analysis:
                    sample_result = {
                        'batch_idx': batch_idx,
                        'name': names[0] if names else f'batch_{batch_idx}',
                        'length': len(pred_seq),
                        'recovery': float(recovery),
                        'perplexity': float(perplexity),
                        'predicted_sequence': ''.join([self.alphabet[idx] for idx in pred_seq]),
                        'target_sequence': ''.join([self.alphabet[idx] for idx in target_seq]),
                    }
                    detailed_results.append(sample_result)

                if (batch_idx + 1) % 10 == 0:
                    print(f"Processed {batch_idx + 1} batches...")

        # Calculate overall metrics
        overall_results = self._calculate_overall_metrics(
            all_predictions, all_targets, all_recoveries, all_perplexities
        )

        # Store results
        self.results = {
            'overall': overall_results,
            'detailed': detailed_results if detailed_analysis else None,
            'model_info': {
                'checkpoint': self.model_checkpoint,
                'device': str(self.device),
                'total_samples': total_samples,
                'avg_loss': total_loss / total_samples if total_samples > 0 else 0
            }
        }

        return self.results

    def _calculate_overall_metrics(self, predictions, targets, recoveries, perplexities):
        """Calculate comprehensive evaluation metrics"""
        # Basic metrics
        overall_recovery = np.mean(recoveries)
        overall_perplexity = np.mean(perplexities)

        # Classification metrics
        precision, recall, f1, support = precision_recall_fscore_support(
            targets, predictions, average=None, labels=[0, 1, 2, 3]
        )
        macro_f1 = np.mean(f1)

        # Per-nucleotide metrics
        nucleotide_metrics = {}
        for i, nt in enumerate(self.alphabet):
            nucleotide_metrics[nt] = {
                'precision': float(precision[i]),
                'recall': float(recall[i]),
                'f1_score': float(f1[i]),
                'support': int(support[i])
            }

        # Confusion matrix
        conf_matrix = confusion_matrix(targets, predictions, labels=[0, 1, 2, 3])

        # Overall accuracy
        overall_accuracy = (np.array(predictions) == np.array(targets)).mean()

        return {
            'recovery': float(overall_recovery),
            'perplexity': float(overall_perplexity),
            'accuracy': float(overall_accuracy),
            'macro_f1': float(macro_f1),
            'nucleotide_metrics': nucleotide_metrics,
            'confusion_matrix': conf_matrix.tolist(),
            'num_samples': len(recoveries),
            'recovery_stats': {
                'mean': float(np.mean(recoveries)),
                'std': float(np.std(recoveries)),
                'min': float(np.min(recoveries)),
                'max': float(np.max(recoveries)),
                'median': float(np.median(recoveries))
            },
            'perplexity_stats': {
                'mean': float(np.mean(perplexities)),
                'std': float(np.std(perplexities)),
                'min': float(np.min(perplexities)),
                'max': float(np.max(perplexities)),
                'median': float(np.median(perplexities))
            }
        }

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

    def generate_report(self, output_file=None):
        """Generate comprehensive evaluation report"""
        if not self.results:
            raise RuntimeError("No evaluation results available. Run evaluate_model() first.")

        report_lines = []
        report_lines.append("=" * 60)
        report_lines.append("RDesign Model Evaluation Report")
        report_lines.append("=" * 60)
        report_lines.append("")

        # Model information
        model_info = self.results['model_info']
        report_lines.append(f"Model Checkpoint: {model_info['checkpoint']}")
        report_lines.append(f"Device: {model_info['device']}")
        report_lines.append(f"Total Samples: {model_info['total_samples']}")
        report_lines.append(f"Average Loss: {model_info['avg_loss']:.4f}")
        report_lines.append("")

        # Overall performance
        overall = self.results['overall']
        report_lines.append("OVERALL PERFORMANCE")
        report_lines.append("-" * 20)
        report_lines.append(f"Recovery Rate: {overall['recovery']:.4f} ({overall['recovery']*100:.2f}%)")
        report_lines.append(f"Perplexity: {overall['perplexity']:.4f}")
        report_lines.append(f"Accuracy: {overall['accuracy']:.4f}")
        report_lines.append(f"Macro F1-Score: {overall['macro_f1']:.4f}")
        report_lines.append("")

        # Per-nucleotide performance
        report_lines.append("PER-NUCLEOTIDE PERFORMANCE")
        report_lines.append("-" * 30)
        report_lines.append(f"{'Nucleotide':<10} {'Precision':<10} {'Recall':<10} {'F1-Score':<10} {'Support':<10}")
        report_lines.append("-" * 60)

        for nt, metrics in overall['nucleotide_metrics'].items():
            report_lines.append(
                f"{nt:<10} {metrics['precision']:<10.4f} {metrics['recall']:<10.4f} "
                f"{metrics['f1_score']:<10.4f} {metrics['support']:<10}"
            )
        report_lines.append("")

        # Recovery statistics
        recovery_stats = overall['recovery_stats']
        report_lines.append("RECOVERY STATISTICS")
        report_lines.append("-" * 20)
        report_lines.append(f"Mean: {recovery_stats['mean']:.4f}")
        report_lines.append(f"Standard Deviation: {recovery_stats['std']:.4f}")
        report_lines.append(f"Minimum: {recovery_stats['min']:.4f}")
        report_lines.append(f"Maximum: {recovery_stats['max']:.4f}")
        report_lines.append(f"Median: {recovery_stats['median']:.4f}")
        report_lines.append("")

        # Perplexity statistics
        perp_stats = overall['perplexity_stats']
        report_lines.append("PERPLEXITY STATISTICS")
        report_lines.append("-" * 22)
        report_lines.append(f"Mean: {perp_stats['mean']:.4f}")
        report_lines.append(f"Standard Deviation: {perp_stats['std']:.4f}")
        report_lines.append(f"Minimum: {perp_stats['min']:.4f}")
        report_lines.append(f"Maximum: {perp_stats['max']:.4f}")
        report_lines.append(f"Median: {perp_stats['median']:.4f}")
        report_lines.append("")

        report_text = '\n'.join(report_lines)

        # Print to console
        print(report_text)

        # Save to file if requested
        if output_file:
            with open(output_file, 'w') as f:
                f.write(report_text)
            print(f"\nReport saved to: {output_file}")

        return report_text

    def plot_results(self, output_dir=None):
        """Create visualization plots of evaluation results"""
        if not self.results:
            raise RuntimeError("No evaluation results available. Run evaluate_model() first.")

        # Create output directory if specified
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)

        # Set up plotting style
        plt.style.use('default')
        sns.set_palette("husl")

        # Create figure with subplots
        fig, axes = plt.subplots(2, 3, figsize=(18, 12))
        fig.suptitle('RDesign Model Evaluation Results', fontsize=16)

        overall = self.results['overall']

        # 1. Recovery distribution
        if self.results['detailed']:
            recoveries = [sample['recovery'] for sample in self.results['detailed']]
            axes[0, 0].hist(recoveries, bins=30, alpha=0.7, edgecolor='black')
            axes[0, 0].set_title('Recovery Rate Distribution')
            axes[0, 0].set_xlabel('Recovery Rate')
            axes[0, 0].set_ylabel('Frequency')
            axes[0, 0].axvline(overall['recovery'], color='red', linestyle='--',
                             label=f'Mean: {overall["recovery"]:.3f}')
            axes[0, 0].legend()

        # 2. Perplexity distribution
        if self.results['detailed']:
            perplexities = [sample['perplexity'] for sample in self.results['detailed']]
            axes[0, 1].hist(perplexities, bins=30, alpha=0.7, edgecolor='black')
            axes[0, 1].set_title('Perplexity Distribution')
            axes[0, 1].set_xlabel('Perplexity')
            axes[0, 1].set_ylabel('Frequency')
            axes[0, 1].axvline(overall['perplexity'], color='red', linestyle='--',
                             label=f'Mean: {overall["perplexity"]:.3f}')
            axes[0, 1].legend()

        # 3. Per-nucleotide F1 scores
        nucleotides = list(overall['nucleotide_metrics'].keys())
        f1_scores = [overall['nucleotide_metrics'][nt]['f1_score'] for nt in nucleotides]

        axes[0, 2].bar(nucleotides, f1_scores, alpha=0.7)
        axes[0, 2].set_title('Per-Nucleotide F1 Scores')
        axes[0, 2].set_xlabel('Nucleotide')
        axes[0, 2].set_ylabel('F1 Score')
        axes[0, 2].set_ylim(0, 1)

        # Add value labels on bars
        for i, v in enumerate(f1_scores):
            axes[0, 2].text(i, v + 0.01, f'{v:.3f}', ha='center', va='bottom')

        # 4. Confusion Matrix
        conf_matrix = np.array(overall['confusion_matrix'])
        im = axes[1, 0].imshow(conf_matrix, interpolation='nearest', cmap=plt.cm.Blues)
        axes[1, 0].set_title('Confusion Matrix')

        tick_marks = np.arange(len(nucleotides))
        axes[1, 0].set_xticks(tick_marks)
        axes[1, 0].set_yticks(tick_marks)
        axes[1, 0].set_xticklabels(nucleotides)
        axes[1, 0].set_yticklabels(nucleotides)
        axes[1, 0].set_xlabel('Predicted')
        axes[1, 0].set_ylabel('True')

        # Add text annotations
        thresh = conf_matrix.max() / 2.
        for i in range(conf_matrix.shape[0]):
            for j in range(conf_matrix.shape[1]):
                axes[1, 0].text(j, i, format(conf_matrix[i, j], 'd'),
                               ha="center", va="center",
                               color="white" if conf_matrix[i, j] > thresh else "black")

        # 5. Precision vs Recall
        precision_scores = [overall['nucleotide_metrics'][nt]['precision'] for nt in nucleotides]
        recall_scores = [overall['nucleotide_metrics'][nt]['recall'] for nt in nucleotides]

        axes[1, 1].scatter(recall_scores, precision_scores, s=100, alpha=0.7)
        for i, nt in enumerate(nucleotides):
            axes[1, 1].annotate(nt, (recall_scores[i], precision_scores[i]),
                               xytext=(5, 5), textcoords='offset points')

        axes[1, 1].set_title('Precision vs Recall')
        axes[1, 1].set_xlabel('Recall')
        axes[1, 1].set_ylabel('Precision')
        axes[1, 1].set_xlim(0, 1)
        axes[1, 1].set_ylim(0, 1)
        axes[1, 1].grid(True, alpha=0.3)

        # 6. Summary metrics
        axes[1, 2].axis('off')

        summary_text = f"""
Key Metrics:
• Recovery: {overall['recovery']:.4f}
• Perplexity: {overall['perplexity']:.4f}
• Accuracy: {overall['accuracy']:.4f}
• Macro F1: {overall['macro_f1']:.4f}

Dataset:
• Samples: {overall['num_samples']:,}
• Device: {self.results['model_info']['device']}
"""

        axes[1, 2].text(0.1, 0.5, summary_text, fontsize=12, verticalalignment='center',
                        bbox=dict(boxstyle="round,pad=0.5", facecolor="lightblue", alpha=0.7))

        plt.tight_layout()

        # Save plot if output directory specified
        if output_dir:
            plot_path = os.path.join(output_dir, 'evaluation_plots.png')
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            print(f"Plots saved to: {plot_path}")

        plt.show()

    def save_results(self, output_file):
        """Save evaluation results to JSON file"""
        if not self.results:
            raise RuntimeError("No evaluation results available. Run evaluate_model() first.")

        with open(output_file, 'w') as f:
            json.dump(self.results, f, indent=2, default=str)

        print(f"Results saved to: {output_file}")


def main():
    """Example usage of model evaluation"""
    import argparse

    parser = argparse.ArgumentParser(description='RDesign Model Evaluation')
    parser.add_argument('--checkpoint', type=str, required=True,
                       help='Path to RDesign model checkpoint')
    parser.add_argument('--data_root', type=str, default='./data/RNAsolo/',
                       help='Path to dataset root directory')
    parser.add_argument('--device', type=str, default='auto',
                       help='Computing device (auto/cuda/cpu)')
    parser.add_argument('--output_dir', type=str, default='./evaluation_results',
                       help='Output directory for results and plots')
    parser.add_argument('--batch_size', type=int, default=8,
                       help='Batch size for evaluation')
    parser.add_argument('--detailed', action='store_true',
                       help='Perform detailed per-sample analysis')

    args = parser.parse_args()

    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)

    print("=== RDesign Model Evaluation ===")
    print(f"Checkpoint: {args.checkpoint}")
    print(f"Data root: {args.data_root}")
    print(f"Output directory: {args.output_dir}")
    print()

    # Set random seed
    set_seed(111)

    # Initialize evaluator
    evaluator = ModelEvaluator(model_checkpoint=args.checkpoint, device=args.device)

    # Load model
    try:
        evaluator.load_model()
    except Exception as e:
        print(f"Error loading model: {e}")
        return

    # Load test data
    try:
        test_loader = load_data(
            batch_size=args.batch_size,
            data_root=args.data_root,
            num_workers=0,
            load_full_data=False
        )
        print(f"Loaded test data with {len(test_loader)} batches")
    except Exception as e:
        print(f"Error loading data: {e}")
        return

    # Run evaluation
    try:
        results = evaluator.evaluate_model(test_loader, detailed_analysis=args.detailed)

        # Generate report
        report_file = os.path.join(args.output_dir, 'evaluation_report.txt')
        evaluator.generate_report(output_file=report_file)

        # Create plots
        evaluator.plot_results(output_dir=args.output_dir)

        # Save results
        results_file = os.path.join(args.output_dir, 'evaluation_results.json')
        evaluator.save_results(results_file)

        print(f"\nEvaluation complete! Results saved to: {args.output_dir}")

    except Exception as e:
        print(f"Error during evaluation: {e}")


if __name__ == "__main__":
    main()