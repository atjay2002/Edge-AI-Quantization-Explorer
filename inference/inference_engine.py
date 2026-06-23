"""
TensorFlow Lite Inference Service
Handles model loading and inference execution
"""
import time
from typing import Dict, List, Tuple, Optional
from pathlib import Path
import numpy as np
import tensorflow as tf

from model_registry import ModelRegistry, ModelMetadata, get_imagenet_labels
from utils import setup_logging, load_and_preprocess_image
from system_monitor import SystemMonitor

logger = setup_logging(__name__)


class InferenceResult:
    """Container for inference results"""

    def __init__(
        self,
        predictions: List[Tuple[str, float]],
        latency_ms: float,
        model_id: str,
        variant: str,
        backend: str,
        system_metrics: Optional[Dict] = None
    ):
        """
        Initialize inference result

        Args:
            predictions: List of (class_name, confidence) tuples
            latency_ms: Inference latency in milliseconds
            model_id: Model identifier
            variant: Quantization variant
            backend: Backend used (CPU/GPU)
            system_metrics: Optional system metrics during inference
        """
        self.predictions = predictions
        self.latency_ms = latency_ms
        self.model_id = model_id
        self.variant = variant
        self.backend = backend
        self.system_metrics = system_metrics or {}

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "predictions": [{"class": c, "confidence": float(conf)} for c, conf in self.predictions],
            "latency_ms": self.latency_ms,
            "model_id": self.model_id,
            "variant": self.variant,
            "backend": self.backend,
            "system_metrics": self.system_metrics
        }


class TFLiteInferenceEngine:
    """
    TensorFlow Lite inference engine with CPU/GPU backend support
    """

    def __init__(self):
        """Initialize inference engine"""
        self.interpreters: Dict[str, tf.lite.Interpreter] = {}
        self.class_labels = get_imagenet_labels()
        self.system_monitor = SystemMonitor()

    def load_model(
        self,
        model_path: Path,
        use_gpu: bool = False,
        num_threads: int = 4
    ) -> tf.lite.Interpreter:
        """
        Load TFLite model

        Args:
            model_path: Path to TFLite model
            use_gpu: Whether to use GPU delegate
            num_threads: Number of threads for CPU inference

        Returns:
            TFLite interpreter
        """
        try:
            logger.info(f"Loading model: {model_path}")

            # Try GPU delegate if requested
            if use_gpu:
                try:
                    # Try to use GPU delegate
                    gpu_delegate = tf.lite.experimental.load_delegate('libGLES_mali.so')
                    interpreter = tf.lite.Interpreter(
                        model_path=str(model_path),
                        experimental_delegates=[gpu_delegate]
                    )
                    logger.info("GPU delegate loaded successfully")
                except Exception as e:
                    logger.warning(f"GPU delegate failed, falling back to CPU: {str(e)}")
                    interpreter = tf.lite.Interpreter(
                        model_path=str(model_path),
                        num_threads=num_threads
                    )
            else:
                interpreter = tf.lite.Interpreter(
                    model_path=str(model_path),
                    num_threads=num_threads
                )

            interpreter.allocate_tensors()
            logger.info("Model loaded and tensors allocated")

            return interpreter

        except Exception as e:
            logger.error(f"Failed to load model: {str(e)}")
            raise

    def get_interpreter_key(self, model_path: Path, backend: str) -> str:
        """Generate unique key for interpreter cache"""
        return f"{model_path.stem}_{backend}"

    def get_or_load_interpreter(
        self,
        model_path: Path,
        backend: str = "CPU",
        num_threads: int = 4
    ) -> tf.lite.Interpreter:
        """
        Get cached interpreter or load new one

        Args:
            model_path: Path to TFLite model
            backend: Backend to use (CPU/GPU)
            num_threads: Number of threads

        Returns:
            TFLite interpreter
        """
        key = self.get_interpreter_key(model_path, backend)

        if key not in self.interpreters:
            use_gpu = backend.upper() == "GPU"
            self.interpreters[key] = self.load_model(model_path, use_gpu, num_threads)

        return self.interpreters[key]

    def run_inference(
        self,
        interpreter: tf.lite.Interpreter,
        input_data: np.ndarray,
        monitor_system: bool = False
    ) -> Tuple[np.ndarray, float, Optional[Dict]]:
        """
        Run inference on input data

        Args:
            interpreter: TFLite interpreter
            input_data: Preprocessed input data
            monitor_system: Whether to monitor system metrics

        Returns:
            Tuple of (predictions, latency_ms, system_metrics)
        """
        # Get input/output details
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()

        # Set input tensor
        input_dtype = input_details[0]['dtype']
        if input_dtype == np.uint8:
            # Quantized model - scale input
            input_scale, input_zero_point = input_details[0]['quantization']
            if input_scale != 0:
                input_data = input_data / input_scale + input_zero_point
                input_data = np.clip(input_data, 0, 255).astype(np.uint8)

        interpreter.set_tensor(input_details[0]['index'], input_data.astype(input_dtype))

        # Start system monitoring if requested
        system_metrics = None
        if monitor_system:
            self.system_monitor.start_monitoring()

        # Run inference
        start_time = time.perf_counter()
        interpreter.invoke()
        end_time = time.perf_counter()

        # Stop monitoring
        if monitor_system:
            system_metrics = self.system_monitor.stop_monitoring()

        latency_ms = (end_time - start_time) * 1000

        # Get output
        output_data = interpreter.get_tensor(output_details[0]['index'])

        # Dequantize if needed
        output_dtype = output_details[0]['dtype']
        if output_dtype == np.uint8:
            output_scale, output_zero_point = output_details[0]['quantization']
            if output_scale != 0:
                output_data = (output_data.astype(np.float32) - output_zero_point) * output_scale

        return output_data, latency_ms, system_metrics

    def predict(
        self,
        model_path: Path,
        image_path: Path,
        model_metadata: ModelMetadata,
        backend: str = "CPU",
        num_threads: int = 4,
        top_k: int = 5,
        monitor_system: bool = False
    ) -> InferenceResult:
        """
        Run prediction on an image

        Args:
            model_path: Path to TFLite model
            image_path: Path to input image
            model_metadata: Model metadata
            backend: Backend to use (CPU/GPU)
            num_threads: Number of threads
            top_k: Number of top predictions to return
            monitor_system: Whether to monitor system metrics

        Returns:
            InferenceResult object
        """
        try:
            # Load and preprocess image
            input_data = load_and_preprocess_image(
                str(image_path),
                model_metadata.input_shape[:2],
                model_metadata.preprocessing.get('scale', 1.0),
                model_metadata.preprocessing.get('offset', 0.0)
            )

            # Get interpreter
            interpreter = self.get_or_load_interpreter(model_path, backend, num_threads)

            # Run inference
            output_data, latency_ms, system_metrics = self.run_inference(
                interpreter, input_data, monitor_system
            )

            # Get top-k predictions
            predictions = self._get_top_predictions(output_data[0], top_k)

            # Extract variant from filename
            variant = model_path.stem.split('_')[-1]

            return InferenceResult(
                predictions=predictions,
                latency_ms=latency_ms,
                model_id=model_metadata.id,
                variant=variant,
                backend=backend,
                system_metrics=system_metrics
            )

        except Exception as e:
            logger.error(f"Inference failed: {str(e)}")
            raise

    def _get_top_predictions(
        self,
        output: np.ndarray,
        top_k: int = 5
    ) -> List[Tuple[str, float]]:
        """
        Get top-k predictions from model output

        Args:
            output: Model output array
            top_k: Number of top predictions

        Returns:
            List of (class_name, confidence) tuples
        """
        # Apply softmax if needed
        if output.max() > 1.0 or output.min() < 0.0:
            exp_output = np.exp(output - np.max(output))
            probabilities = exp_output / np.sum(exp_output)
        else:
            probabilities = output

        # Get top-k indices
        top_indices = np.argsort(probabilities)[-top_k:][::-1]

        # Get class names and confidences
        predictions = []
        for idx in top_indices:
            class_name = self.class_labels[idx] if idx < len(self.class_labels) else f"class_{idx}"
            confidence = float(probabilities[idx])
            predictions.append((class_name, confidence))

        return predictions

    def benchmark(
        self,
        model_path: Path,
        model_metadata: ModelMetadata,
        backend: str = "CPU",
        num_threads: int = 4,
        iterations: int = 100,
        warmup_runs: int = 5
    ) -> Dict:
        """
        Benchmark model performance

        Args:
            model_path: Path to TFLite model
            model_metadata: Model metadata
            backend: Backend to use
            num_threads: Number of threads
            iterations: Number of benchmark iterations
            warmup_runs: Number of warmup runs

        Returns:
            Benchmark results dictionary
        """
        try:
            logger.info(f"Benchmarking {model_path.name} on {backend} with {iterations} iterations")

            # Get interpreter
            interpreter = self.get_or_load_interpreter(model_path, backend, num_threads)

            # Create dummy input
            input_details = interpreter.get_input_details()
            input_shape = input_details[0]['shape']
            input_dtype = input_details[0]['dtype']
            dummy_input = np.random.rand(*input_shape).astype(np.float32)

            # Warmup
            for _ in range(warmup_runs):
                interpreter.set_tensor(input_details[0]['index'], dummy_input.astype(input_dtype))
                interpreter.invoke()

            # Benchmark
            latencies = []
            for _ in range(iterations):
                interpreter.set_tensor(input_details[0]['index'], dummy_input.astype(input_dtype))

                start_time = time.perf_counter()
                interpreter.invoke()
                end_time = time.perf_counter()

                latencies.append((end_time - start_time) * 1000)

            # Calculate statistics
            latencies_arr = np.array(latencies)
            results = {
                "mean_latency_ms": float(np.mean(latencies_arr)),
                "median_latency_ms": float(np.median(latencies_arr)),
                "std_latency_ms": float(np.std(latencies_arr)),
                "min_latency_ms": float(np.min(latencies_arr)),
                "max_latency_ms": float(np.max(latencies_arr)),
                "throughput_fps": 1000.0 / np.mean(latencies_arr),
                "iterations": iterations,
                "backend": backend,
                "num_threads": num_threads
            }

            logger.info(f"Benchmark completed: {results['mean_latency_ms']:.2f}ms avg latency")
            return results

        except Exception as e:
            logger.error(f"Benchmark failed: {str(e)}")
            raise

    def clear_cache(self):
        """Clear interpreter cache"""
        self.interpreters.clear()
        logger.info("Interpreter cache cleared")
