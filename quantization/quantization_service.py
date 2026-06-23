"""
TensorFlow Lite Quantization Service
Handles model conversion and quantization
"""
import os
import threading
from typing import Dict, List, Optional, Callable
from pathlib import Path
import numpy as np
import tensorflow as tf

from model_registry import ModelRegistry, ModelMetadata, ModelSource
from utils import setup_logging, get_file_size_mb, ensure_dir
from config import CONVERTED_MODELS_DIR, MODELS_DIR, KERAS_MODELS_CACHE

logger = setup_logging(__name__)


class QuantizationService:
    """
    Service for converting and quantizing TensorFlow models to TFLite format
    """

    def __init__(self):
        """Initialize quantization service"""
        self.conversion_status: Dict[str, Dict] = {}
        self.lock = threading.Lock()

        # Set TensorFlow environment
        os.environ['KERAS_HOME'] = str(KERAS_MODELS_CACHE)

        # Import SystemMonitor for CPU tracking during conversion
        from system_monitor import SystemMonitor
        self.system_monitor = SystemMonitor()

    def get_model_output_path(self, model_id: str) -> Path:
        """
        Get output directory for converted model variants

        Args:
            model_id: Model identifier

        Returns:
            Path to model output directory
        """
        output_dir = CONVERTED_MODELS_DIR / model_id
        ensure_dir(output_dir)
        return output_dir

    def get_variant_path(self, model_id: str, variant: str) -> Path:
        """
        Get path for specific model variant

        Args:
            model_id: Model identifier
            variant: Quantization variant (fp32, fp16, dynamic, int8)

        Returns:
            Path to variant file
        """
        output_dir = self.get_model_output_path(model_id)
        return output_dir / f"{model_id}_{variant}.tflite"

    def variant_exists(self, model_id: str, variant: str) -> bool:
        """
        Check if variant already exists

        Args:
            model_id: Model identifier
            variant: Quantization variant

        Returns:
            True if variant exists
        """
        variant_path = self.get_variant_path(model_id, variant)
        return variant_path.exists()

    def load_keras_model(self, model_metadata: ModelMetadata) -> tf.keras.Model:
        """
        Load base Keras model

        Args:
            model_metadata: Model metadata

        Returns:
            Loaded Keras model
        """
        logger.info(f"Loading Keras model: {model_metadata.keras_app_name}")

        keras_app_name = model_metadata.keras_app_name
        input_shape = model_metadata.input_shape

        # Import the correct model from keras.applications
        if keras_app_name == "MobileNetV2":
            from tensorflow.keras.applications import MobileNetV2
            model = MobileNetV2(weights='imagenet', input_shape=input_shape)
        elif keras_app_name == "InceptionV3":
            from tensorflow.keras.applications import InceptionV3
            model = InceptionV3(weights='imagenet', input_shape=input_shape)
        elif keras_app_name == "ResNet50":
            from tensorflow.keras.applications import ResNet50
            model = ResNet50(weights='imagenet', input_shape=input_shape)
        elif keras_app_name == "EfficientNetB0":
            from tensorflow.keras.applications import EfficientNetB0
            model = EfficientNetB0(weights='imagenet', input_shape=input_shape)
        else:
            raise ValueError(f"Unsupported Keras application: {keras_app_name}")

        logger.info(f"Model loaded successfully: {keras_app_name}")
        return model

    def representative_dataset_gen(self, num_calibration_steps: int = 100):
        """
        Generator for representative dataset (for INT8 quantization)

        Args:
            num_calibration_steps: Number of calibration samples

        Yields:
            Random calibration data
        """
        for _ in range(num_calibration_steps):
            # Generate random data matching input shape
            # In production, use real calibration dataset
            data = np.random.rand(1, 224, 224, 3).astype(np.float32)
            yield [data]

    def convert_to_tflite(
        self,
        model: tf.keras.Model,
        output_path: Path,
        variant: str = "fp32"
    ) -> bool:
        """
        Convert Keras model to TFLite with specified quantization

        Args:
            model: Keras model to convert
            output_path: Output path for TFLite model
            variant: Quantization variant (fp32, fp16, dynamic, int8)

        Returns:
            True if conversion successful
        """
        try:
            logger.info(f"Converting model to TFLite variant: {variant}")

            converter = tf.lite.TFLiteConverter.from_keras_model(model)

            # Apply quantization based on variant
            if variant == "fp16":
                converter.optimizations = [tf.lite.Optimize.DEFAULT]
                converter.target_spec.supported_types = [tf.float16]
                logger.info("Applied FP16 quantization")

            elif variant == "dynamic":
                converter.optimizations = [tf.lite.Optimize.DEFAULT]
                logger.info("Applied dynamic range quantization")

            elif variant == "int8":
                converter.optimizations = [tf.lite.Optimize.DEFAULT]
                converter.representative_dataset = self.representative_dataset_gen
                converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
                converter.inference_input_type = tf.uint8
                converter.inference_output_type = tf.uint8
                logger.info("Applied full integer INT8 quantization")

            else:  # fp32 (default)
                logger.info("No quantization applied (FP32)")

            # Convert
            tflite_model = converter.convert()

            # Save
            ensure_dir(output_path.parent)
            with open(output_path, 'wb') as f:
                f.write(tflite_model)

            size_mb = get_file_size_mb(output_path)
            logger.info(f"Model converted successfully: {output_path} ({size_mb:.2f} MB)")
            return True

        except Exception as e:
            logger.error(f"Conversion failed for variant {variant}: {str(e)}")
            return False

    def convert_model(
        self,
        model_id: str,
        variants: List[str],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, bool]:
        """
        Convert model to specified TFLite variants

        Args:
            model_id: Model identifier
            variants: List of variants to generate
            progress_callback: Optional callback for progress updates

        Returns:
            Dictionary with conversion status for each variant
        """
        results = {}

        try:
            # Get model metadata
            model_metadata = ModelRegistry.get(model_id)
            if not model_metadata:
                logger.error(f"Model not found: {model_id}")
                return {v: False for v in variants}

            # Start system monitoring
            self.system_monitor.start_monitoring()

            # Update status
            with self.lock:
                self.conversion_status[model_id] = {
                    "status": "loading",
                    "progress": 0,
                    "message": "Loading base model...",
                    "cpu_percent": 0,
                    "memory_percent": 0,
                    "temperature_c": None
                }

            # Load base model
            if model_metadata.source == ModelSource.KERAS_APPLICATIONS:
                model = self.load_keras_model(model_metadata)
            else:
                raise NotImplementedError(f"Source {model_metadata.source} not implemented yet")

            # Convert each variant
            total_variants = len(variants)
            for idx, variant in enumerate(variants):
                # Skip if already exists
                if self.variant_exists(model_id, variant):
                    logger.info(f"Variant {variant} already exists, skipping")
                    results[variant] = True
                    continue

                # Get current system metrics
                current_metrics = self.system_monitor.get_current_metrics()

                # Update progress
                progress = int((idx / total_variants) * 100)
                with self.lock:
                    self.conversion_status[model_id] = {
                        "status": "converting",
                        "progress": progress,
                        "message": f"Converting {variant}...",
                        "cpu_percent": current_metrics['cpu_percent'],
                        "memory_percent": current_metrics['memory']['percent'],
                        "temperature_c": current_metrics['temperature_c']
                    }

                if progress_callback:
                    progress_callback(progress, f"Converting {variant}...")

                # Convert
                output_path = self.get_variant_path(model_id, variant)
                success = self.convert_to_tflite(model, output_path, variant)
                results[variant] = success

            # Stop monitoring and get final metrics
            monitoring_results = self.system_monitor.stop_monitoring()

            # Final status
            all_success = all(results.values())
            with self.lock:
                self.conversion_status[model_id] = {
                    "status": "completed" if all_success else "error",
                    "progress": 100,
                    "message": "Conversion completed" if all_success else "Some conversions failed",
                    "cpu_percent": monitoring_results.get('aggregated', {}).get('cpu_mean', 0),
                    "memory_percent": monitoring_results.get('aggregated', {}).get('memory_mean', 0),
                    "temperature_c": monitoring_results.get('aggregated', {}).get('temperature_mean'),
                    "cpu_max": monitoring_results.get('aggregated', {}).get('cpu_max', 0),
                    "memory_max": monitoring_results.get('aggregated', {}).get('memory_max', 0)
                }

            if progress_callback:
                progress_callback(100, "Conversion completed")

        except Exception as e:
            logger.error(f"Conversion error: {str(e)}")
            # Stop monitoring if it was started
            try:
                self.system_monitor.stop_monitoring()
            except:
                pass
            with self.lock:
                self.conversion_status[model_id] = {
                    "status": "error",
                    "progress": 0,
                    "message": str(e),
                    "cpu_percent": 0,
                    "memory_percent": 0,
                    "temperature_c": None
                }
            results = {v: False for v in variants}

        return results

    def convert_model_async(
        self,
        model_id: str,
        variants: List[str],
        callback: Optional[Callable] = None
    ) -> threading.Thread:
        """
        Convert model asynchronously in background thread

        Args:
            model_id: Model identifier
            variants: List of variants to generate
            callback: Optional callback when conversion completes

        Returns:
            Thread handle
        """
        def run_conversion():
            results = self.convert_model(model_id, variants)
            if callback:
                callback(model_id, results)

        thread = threading.Thread(target=run_conversion, daemon=True)
        thread.start()
        return thread

    def get_conversion_status(self, model_id: str) -> Optional[Dict]:
        """
        Get current conversion status for model

        Args:
            model_id: Model identifier

        Returns:
            Status dictionary or None
        """
        with self.lock:
            return self.conversion_status.get(model_id)

    def get_available_variants(self, model_id: str) -> List[Dict[str, any]]:
        """
        Get list of available converted variants for model

        Args:
            model_id: Model identifier

        Returns:
            List of variant information dictionaries
        """
        variants = []
        variant_types = ["fp32", "fp16", "dynamic", "int8"]

        for variant in variant_types:
            variant_path = self.get_variant_path(model_id, variant)
            if variant_path.exists():
                variants.append({
                    "type": variant,
                    "path": str(variant_path),
                    "size_mb": get_file_size_mb(variant_path)
                })

        return variants
