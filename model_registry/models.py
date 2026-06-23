"""
Model Registry - Central configuration for all available models
"""
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from enum import Enum


class ModelType(Enum):
    """Model task types"""
    CLASSIFICATION = "classification"
    DETECTION = "detection"
    SEGMENTATION = "segmentation"


class ModelSource(Enum):
    """Model source types"""
    TENSORFLOW_HUB = "tensorflow_hub"
    KERAS_APPLICATIONS = "keras_applications"
    CUSTOM = "custom"


@dataclass
class ModelMetadata:
    """
    Metadata for a registered model
    """
    id: str
    name: str
    description: str
    model_type: ModelType
    source: ModelSource
    input_shape: Tuple[int, int, int]  # (height, width, channels)
    output_classes: int
    preprocessing: Dict[str, any]
    download_url: Optional[str] = None
    keras_app_name: Optional[str] = None
    size_mb: Optional[float] = None

    def __post_init__(self):
        """Validate and convert enum strings"""
        if isinstance(self.model_type, str):
            self.model_type = ModelType(self.model_type)
        if isinstance(self.source, str):
            self.source = ModelSource(self.source)


class ModelRegistry:
    """
    Central registry for all available models
    """

    _models: Dict[str, ModelMetadata] = {}

    @classmethod
    def register(cls, model: ModelMetadata) -> None:
        """Register a model in the registry"""
        cls._models[model.id] = model

    @classmethod
    def get(cls, model_id: str) -> Optional[ModelMetadata]:
        """Get model metadata by ID"""
        return cls._models.get(model_id)

    @classmethod
    def get_all(cls) -> List[ModelMetadata]:
        """Get all registered models"""
        return list(cls._models.values())

    @classmethod
    def get_by_type(cls, model_type: ModelType) -> List[ModelMetadata]:
        """Get models by type"""
        return [m for m in cls._models.values() if m.model_type == model_type]


# Register built-in classification models
ModelRegistry.register(ModelMetadata(
    id="mobilenet_v2",
    name="MobileNetV2",
    description="Lightweight CNN designed for mobile and edge devices. Excellent balance between accuracy and efficiency.",
    model_type=ModelType.CLASSIFICATION,
    source=ModelSource.KERAS_APPLICATIONS,
    input_shape=(224, 224, 3),
    output_classes=1000,
    preprocessing={
        "scale": 1.0/127.5,
        "offset": -1.0,
        "resize_method": "bilinear"
    },
    keras_app_name="MobileNetV2",
    size_mb=14.0
))

ModelRegistry.register(ModelMetadata(
    id="efficientnet_lite0",
    name="EfficientNet Lite0",
    description="Optimized version of EfficientNet for edge devices. Better accuracy than MobileNet with similar efficiency.",
    model_type=ModelType.CLASSIFICATION,
    source=ModelSource.TENSORFLOW_HUB,
    input_shape=(224, 224, 3),
    output_classes=1000,
    preprocessing={
        "scale": 1.0/255.0,
        "offset": 0.0,
        "resize_method": "bilinear"
    },
    download_url="https://tfhub.dev/tensorflow/efficientnet/lite0/classification/2",
    size_mb=4.9
))

ModelRegistry.register(ModelMetadata(
    id="inception_v3",
    name="InceptionV3",
    description="Deep CNN with inception modules. Higher accuracy but more computational requirements.",
    model_type=ModelType.CLASSIFICATION,
    source=ModelSource.KERAS_APPLICATIONS,
    input_shape=(299, 299, 3),
    output_classes=1000,
    preprocessing={
        "scale": 1.0/127.5,
        "offset": -1.0,
        "resize_method": "bilinear"
    },
    keras_app_name="InceptionV3",
    size_mb=92.0
))


def get_imagenet_labels() -> List[str]:
    """
    Get ImageNet class labels
    Returns list of 1000 class names
    """
    # ImageNet 1000 classes (abbreviated list - full list would be downloaded)
    return [
        "tench", "goldfish", "great white shark", "tiger shark", "hammerhead",
        "electric ray", "stingray", "cock", "hen", "ostrich", "brambling",
        "goldfinch", "house finch", "junco", "indigo bunting", "robin",
        "bulbul", "jay", "magpie", "chickadee", "water ouzel", "kite",
        "bald eagle", "vulture", "great grey owl", "European fire salamander"
        # ... (truncated for brevity - full implementation would load from file)
    ] + [f"class_{i}" for i in range(26, 1000)]
