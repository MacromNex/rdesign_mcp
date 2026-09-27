"""
Interface layer for accessing RDesign repository components.

This module provides lazy loading and standardized access to the RDesign
repository components, minimizing import overhead and providing fallbacks.
"""

import sys
from pathlib import Path
from typing import Optional, Tuple, Any


def get_repo_path() -> Path:
    """
    Get the path to the RDesign repository.

    Returns:
        Path to RDesign repo
    """
    return Path(__file__).parent.parent.parent / "repo" / "RDesign"


def lazy_import_rdesign():
    """
    Lazy import of RDesign repository modules.

    Returns:
        Tuple of (RDesign class, success flag)
    """
    repo_path = get_repo_path()
    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))

    try:
        from methods import RDesign
        return RDesign, True
    except ImportError as e:
        print(f"Warning: Cannot import RDesign methods: {e}")
        return None, False


def get_rdesign_components():
    """
    Get RDesign model and API components with lazy loading.

    Returns:
        Tuple of (RDesign, load_data) or (None, None) if import fails

    Raises:
        ImportError: If RDesign modules cannot be loaded
    """
    repo_path = get_repo_path()
    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))

    try:
        from methods import RDesign
        from API import load_data
        return RDesign, load_data
    except ImportError as e:
        raise ImportError(f"Cannot load RDesign modules. Ensure repo is available: {e}")


def get_dataloader_components():
    """
    Get RDesign data loading components with lazy loading.

    Returns:
        Tuple of (load_data, RPuzzlesDataset) or (None, None) if import fails
    """
    repo_path = get_repo_path()
    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))

    try:
        from API.dataloader import load_data
        from API.rpuzzles_dataset import RPuzzlesDataset
        return load_data, RPuzzlesDataset
    except ImportError as e:
        print(f"Warning: Cannot load RDesign data components: {e}")
        return None, None


def get_featurizer_components():
    """
    Get RDesign featurization components with lazy loading.

    Returns:
        Tuple of featurizer functions or None if import fails
    """
    repo_path = get_repo_path()
    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))

    try:
        from API.featurizer import featurize_HC
        return featurize_HC
    except ImportError as e:
        print(f"Warning: Cannot load RDesign featurizer: {e}")
        return None


def get_utils_components():
    """
    Get RDesign utility components with lazy loading.

    Returns:
        Tuple of utility functions or None if import fails
    """
    repo_path = get_repo_path()
    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))

    try:
        from utils import set_seed, print_log
        return set_seed, print_log
    except ImportError as e:
        print(f"Warning: Cannot load RDesign utils: {e}")
        return None, None


def check_repo_availability() -> dict:
    """
    Check availability of RDesign repository components.

    Returns:
        Dict with availability status of each component
    """
    repo_path = get_repo_path()
    status = {
        'repo_path_exists': repo_path.exists(),
        'repo_path': str(repo_path),
        'components': {}
    }

    if not repo_path.exists():
        return status

    # Check individual components
    components_to_check = [
        ('methods.RDesign', 'methods', 'RDesign'),
        ('API.load_data', 'API', 'load_data'),
        ('API.dataloader', 'API.dataloader', 'load_data'),
        ('API.rpuzzles_dataset', 'API.rpuzzles_dataset', 'RPuzzlesDataset'),
        ('API.featurizer', 'API.featurizer', 'featurize_HC'),
        ('utils', 'utils', 'set_seed'),
    ]

    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))

    for component_name, module_name, attr_name in components_to_check:
        try:
            module = __import__(module_name, fromlist=[attr_name])
            getattr(module, attr_name)
            status['components'][component_name] = True
        except (ImportError, AttributeError) as e:
            status['components'][component_name] = False

    return status


def validate_model_checkpoint(checkpoint_path: str) -> dict:
    """
    Validate RDesign model checkpoint file.

    Args:
        checkpoint_path: Path to checkpoint file

    Returns:
        Dict with validation results
    """
    checkpoint_path = Path(checkpoint_path)

    validation = {
        'exists': checkpoint_path.exists(),
        'path': str(checkpoint_path),
        'size_mb': 0,
        'loadable': False,
        'device_compatible': False
    }

    if not validation['exists']:
        return validation

    try:
        # Get file size
        validation['size_mb'] = checkpoint_path.stat().st_size / (1024 * 1024)

        # Try to load with torch
        import torch
        state_dict = torch.load(checkpoint_path, map_location='cpu')
        validation['loadable'] = True

        # Check if it's a state dict
        if isinstance(state_dict, dict):
            validation['num_parameters'] = len(state_dict)
            validation['parameter_names'] = list(state_dict.keys())[:5]  # First 5 keys

        # Check device compatibility
        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        torch.load(checkpoint_path, map_location=device)
        validation['device_compatible'] = True

    except Exception as e:
        validation['error'] = str(e)

    return validation