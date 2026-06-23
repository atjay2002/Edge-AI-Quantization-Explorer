"""
Utility functions for the Edge AI Quantization Explorer
"""
import os
import json
import logging
from typing import Tuple, Optional, Dict, Any
from pathlib import Path
from datetime import datetime
import numpy as np
from PIL import Image

from config import ALLOWED_IMAGE_EXTENSIONS, ALLOWED_MODEL_EXTENSIONS, LOG_FILE, LOG_FORMAT, LOG_LEVEL


def setup_logging(name: str = __name__) -> logging.Logger:
    """
    Set up logging configuration

    Args:
        name: Logger name

    Returns:
        Configured logger
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, LOG_LEVEL))

    # File handler
    if not logger.handlers:
        fh = logging.FileHandler(LOG_FILE)
        fh.setLevel(logging.DEBUG)
        formatter = logging.Formatter(LOG_FORMAT)
        fh.setFormatter(formatter)
        logger.addHandler(fh)

        # Console handler
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        ch.setFormatter(formatter)
        logger.addHandler(ch)

    return logger


def allowed_file(filename: str, allowed_extensions: set) -> bool:
    """
    Check if file extension is allowed

    Args:
        filename: Name of the file
        allowed_extensions: Set of allowed extensions

    Returns:
        True if extension is allowed
    """
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions


def allowed_image(filename: str) -> bool:
    """Check if image file extension is allowed"""
    return allowed_file(filename, ALLOWED_IMAGE_EXTENSIONS)


def allowed_model(filename: str) -> bool:
    """Check if model file extension is allowed"""
    return allowed_file(filename, ALLOWED_MODEL_EXTENSIONS)


def load_and_preprocess_image(
    image_path: str,
    target_size: Tuple[int, int],
    scale: float = 1.0,
    offset: float = 0.0
) -> np.ndarray:
    """
    Load and preprocess an image for model inference

    Args:
        image_path: Path to the image file
        target_size: Target size (height, width)
        scale: Scaling factor for pixel values
        offset: Offset to add after scaling

    Returns:
        Preprocessed image as numpy array
    """
    img = Image.open(image_path).convert('RGB')
    img = img.resize((target_size[1], target_size[0]), Image.BILINEAR)
    img_array = np.array(img, dtype=np.float32)

    # Apply preprocessing
    img_array = img_array * scale + offset

    # Add batch dimension
    img_array = np.expand_dims(img_array, axis=0)

    return img_array


def save_json(data: Dict[str, Any], filepath: Path) -> None:
    """
    Save data to JSON file

    Args:
        data: Data to save
        filepath: Path to save the file
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)


def load_json(filepath: Path) -> Optional[Dict[str, Any]]:
    """
    Load data from JSON file

    Args:
        filepath: Path to the JSON file

    Returns:
        Loaded data or None if file doesn't exist
    """
    if not filepath.exists():
        return None

    with open(filepath, 'r') as f:
        return json.load(f)


def format_bytes(bytes_size: int) -> str:
    """
    Format bytes to human-readable format

    Args:
        bytes_size: Size in bytes

    Returns:
        Formatted string (e.g., "1.5 MB")
    """
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.2f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.2f} TB"


def format_timestamp(timestamp: Optional[datetime] = None) -> str:
    """
    Format timestamp for display

    Args:
        timestamp: Datetime object (defaults to now)

    Returns:
        Formatted timestamp string
    """
    if timestamp is None:
        timestamp = datetime.now()
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")


def safe_division(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    Perform safe division with default value for division by zero

    Args:
        numerator: Numerator
        denominator: Denominator
        default: Default value if denominator is zero

    Returns:
        Division result or default
    """
    try:
        if denominator == 0:
            return default
        return numerator / denominator
    except (ZeroDivisionError, TypeError):
        return default


def get_file_size_mb(filepath: Path) -> float:
    """
    Get file size in megabytes

    Args:
        filepath: Path to the file

    Returns:
        File size in MB
    """
    if not filepath.exists():
        return 0.0
    return filepath.stat().st_size / (1024 * 1024)


def ensure_dir(directory: Path) -> None:
    """
    Ensure directory exists, create if it doesn't

    Args:
        directory: Directory path
    """
    directory.mkdir(parents=True, exist_ok=True)


class NumpyEncoder(json.JSONEncoder):
    """JSON encoder that handles NumPy types"""
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return super(NumpyEncoder, self).default(obj)
