"""
RNA-specific utility functions for sequence analysis and processing.

These functions handle RNA sequence analysis, nucleotide composition,
statistics, and conversions between different representations.
"""

from typing import List, Dict, Any, Optional, Union
from collections import Counter
import numpy as np


def analyze_nucleotide_composition(sequences: List[str],
                                 valid_nucleotides: str = "AUCG") -> Dict[str, float]:
    """
    Analyze nucleotide composition across RNA sequences.

    Args:
        sequences: List of RNA sequences
        valid_nucleotides: Valid nucleotides to consider

    Returns:
        Dict mapping nucleotide -> frequency
    """
    nucleotide_counts = Counter()
    total_nucleotides = 0

    for seq in sequences:
        for nucleotide in seq.upper():
            if nucleotide in valid_nucleotides:
                nucleotide_counts[nucleotide] += 1
                total_nucleotides += 1

    if total_nucleotides == 0:
        return {nt: 0.0 for nt in valid_nucleotides}

    composition = {}
    for nucleotide in valid_nucleotides:
        composition[nucleotide] = nucleotide_counts[nucleotide] / total_nucleotides

    return composition


def calculate_sequence_statistics(sequences: List[str]) -> Dict[str, Any]:
    """
    Calculate comprehensive statistics for RNA sequences.

    Args:
        sequences: List of RNA sequences

    Returns:
        Dict with sequence statistics including length stats and composition
    """
    if not sequences:
        return {}

    lengths = [len(seq) for seq in sequences]

    stats = {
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

    return stats


def convert_sequence_to_indices(sequence: str, alphabet: str = "AUCG") -> List[int]:
    """
    Convert RNA sequence string to list of nucleotide indices.

    Args:
        sequence: RNA sequence string
        alphabet: Nucleotide alphabet

    Returns:
        List of indices corresponding to nucleotides
    """
    nucleotide_to_idx = {nt: i for i, nt in enumerate(alphabet)}
    return [nucleotide_to_idx.get(nt.upper(), 0) for nt in sequence]


def convert_indices_to_sequence(indices: List[int], alphabet: str = "AUCG") -> str:
    """
    Convert list of nucleotide indices to RNA sequence string.

    Args:
        indices: List of nucleotide indices
        alphabet: Nucleotide alphabet

    Returns:
        RNA sequence string
    """
    return ''.join([alphabet[i] for i in indices])


def validate_rna_sequence(sequence: str, valid_nucleotides: str = "AUCG") -> Dict[str, Any]:
    """
    Validate RNA sequence and report issues.

    Args:
        sequence: RNA sequence to validate
        valid_nucleotides: Valid nucleotides

    Returns:
        Dict with validation results
    """
    sequence = sequence.upper().strip()

    invalid_chars = set(sequence) - set(valid_nucleotides)
    valid_count = sum(1 for nt in sequence if nt in valid_nucleotides)

    return {
        'is_valid': len(invalid_chars) == 0,
        'length': len(sequence),
        'valid_nucleotides': valid_count,
        'invalid_characters': list(invalid_chars),
        'composition': analyze_nucleotide_composition([sequence], valid_nucleotides)
    }


def parse_pdb_rna_sequence(pdb_file: Union[str, 'Path'],
                          rna_map: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
    """
    Simple PDB parser for RNA sequences from structure files.

    Args:
        pdb_file: Path to PDB file
        rna_map: Mapping from residue names to nucleotides

    Returns:
        Dict with sequence information or None if parsing fails
    """
    if rna_map is None:
        rna_map = {
            'ADE': 'A', 'URA': 'U', 'GUA': 'G', 'CYT': 'C',
            'A': 'A', 'U': 'U', 'G': 'G', 'C': 'C'
        }

    required_atoms = ['P', "C1'", 'N1', 'N9']

    try:
        from pathlib import Path
        pdb_file = Path(pdb_file)

        with open(pdb_file, 'r') as f:
            lines = f.readlines()

        atoms = []
        for line in lines:
            if line.startswith('ATOM') and line[12:16].strip() in required_atoms:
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

        sequence = ''.join([rna_map.get(res[2], 'N') for res in residues])

        return {
            'file_name': pdb_file.name,
            'atoms': atoms,
            'sequence': sequence,
            'length': len(sequence),
            'num_atoms': len(atoms),
            'chains': list(set(atom['chain'] for atom in atoms))
        }

    except Exception as e:
        print(f"Error parsing PDB file {pdb_file}: {e}")
        return None


def calculate_gc_content(sequence: str) -> float:
    """
    Calculate GC content of RNA sequence.

    Args:
        sequence: RNA sequence

    Returns:
        GC content as fraction (0.0 to 1.0)
    """
    sequence = sequence.upper()
    gc_count = sequence.count('G') + sequence.count('C')
    total_count = len([nt for nt in sequence if nt in 'AUCG'])

    return gc_count / total_count if total_count > 0 else 0.0


def find_base_pairs(sequence: str, structure: str) -> List[tuple]:
    """
    Find base pairs from dot-bracket structure notation.

    Args:
        sequence: RNA sequence
        structure: Dot-bracket structure

    Returns:
        List of (position1, position2) base pairs
    """
    if len(sequence) != len(structure):
        raise ValueError("Sequence and structure must have same length")

    stack = []
    pairs = []

    for i, char in enumerate(structure):
        if char == '(':
            stack.append(i)
        elif char == ')' and stack:
            j = stack.pop()
            pairs.append((j, i))

    return pairs


def calculate_secondary_structure_metrics(sequence: str, structure: str) -> Dict[str, Any]:
    """
    Calculate metrics for RNA secondary structure.

    Args:
        sequence: RNA sequence
        structure: Dot-bracket structure

    Returns:
        Dict with structure metrics
    """
    pairs = find_base_pairs(sequence, structure)

    # Count different structure elements
    paired_positions = set()
    for i, j in pairs:
        paired_positions.add(i)
        paired_positions.add(j)

    unpaired_count = len(sequence) - len(paired_positions)
    stem_count = len(pairs)

    return {
        'sequence_length': len(sequence),
        'base_pairs': len(pairs),
        'paired_nucleotides': len(paired_positions),
        'unpaired_nucleotides': unpaired_count,
        'pairing_ratio': len(paired_positions) / len(sequence) if sequence else 0,
        'base_pair_list': pairs
    }