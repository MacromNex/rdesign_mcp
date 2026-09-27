"""
Common utility functions shared across RDesign MCP scripts.

These functions handle device setup, seeding, configuration loading,
and other basic operations needed by all scripts.
"""

import argparse
import json
import os
from pathlib import Path
from typing import Dict, Any, Union, Tuple
import numpy as np
import torch


def set_seed(seed: int) -> None:
    """
    Set random seeds for reproducibility across all libraries.

    Args:
        seed: Random seed value
    """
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
    """
    Setup computing device with automatic detection.

    Args:
        device: Device specification ('auto', 'cuda', 'cpu', or specific like 'cuda:0')

    Returns:
        torch.device: Configured device
    """
    if device == 'auto':
        return torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    return torch.device(device)


def to_device(tensors: Tuple, device: torch.device) -> Tuple:
    """
    Move tensors to device, handling both numpy arrays and PyTorch tensors.

    Args:
        tensors: Tuple of tensors or arrays to move
        device: Target device

    Returns:
        Tuple of tensors moved to device
    """
    result = []
    for t in tensors:
        if isinstance(t, np.ndarray):
            result.append(torch.from_numpy(t).to(device))
        elif hasattr(t, 'to'):
            result.append(t.to(device))
        else:
            result.append(t)  # Keep as-is if not a tensor
    return tuple(result)


def create_default_args(config: Dict[str, Any]) -> argparse.Namespace:
    """
    Create argparse.Namespace from configuration dictionary.

    Args:
        config: Configuration dictionary

    Returns:
        argparse.Namespace: Arguments namespace
    """
    args = argparse.Namespace()
    for key, value in config.items():
        setattr(args, key, value)
    return args


def load_config(config_path: Union[str, Path]) -> Dict[str, Any]:
    """
    Load configuration from JSON file with inheritance support.

    Args:
        config_path: Path to configuration file

    Returns:
        Dict: Loaded configuration

    Raises:
        FileNotFoundError: If config file doesn't exist
        json.JSONDecodeError: If config file is invalid JSON
    """
    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(config_path, 'r') as f:
        config = json.load(f)

    # Handle inheritance (simple version)
    if 'inherits_from' in config:
        parent_path = config_path.parent / config['inherits_from']
        if parent_path.exists():
            parent_config = load_config(parent_path)
            # Merge configs (child overrides parent)
            merged_config = parent_config.copy()
            merged_config.update(config)
            config = merged_config
        del config['inherits_from']

    return config


def validate_paths(*paths: Union[str, Path]) -> None:
    """
    Validate that required paths exist.

    Args:
        *paths: Variable number of paths to validate

    Raises:
        FileNotFoundError: If any path doesn't exist
    """
    for path in paths:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Required path not found: {path}")


def ensure_directory(path: Union[str, Path]) -> Path:
    """
    Ensure directory exists, creating it if necessary.

    Args:
        path: Directory path

    Returns:
        Path: Resolved path object
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_json(data: Any, output_path: Union[str, Path], indent: int = 2) -> None:
    """
    Save data to JSON file with pretty formatting.

    Args:
        data: Data to save
        output_path: Output file path
        indent: JSON indentation level
    """
    output_path = Path(output_path)
    ensure_directory(output_path.parent)

    with open(output_path, 'w') as f:
        json.dump(data, f, indent=indent)


def get_model_info(model: torch.nn.Module) -> Dict[str, Any]:
    """
    Get basic information about a PyTorch model.

    Args:
        model: PyTorch model

    Returns:
        Dict: Model information including parameter count, device, etc.
    """
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)

    # Get device of first parameter
    device = next(model.parameters()).device if total_params > 0 else "unknown"

    return {
        'total_parameters': total_params,
        'trainable_parameters': trainable_params,
        'device': str(device),
        'training_mode': model.training
    }