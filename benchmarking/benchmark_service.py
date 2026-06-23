"""
Benchmarking Service
Advanced benchmarking with system monitoring
"""
import time
from typing import Dict, List, Optional
from pathlib import Path
import numpy as np

from model_registry import ModelMetadata
from inference import TFLiteInferenceEngine
from system_monitor import SystemMonitor, LoadGenerator
from utils import setup_logging, get_file_size_mb
from config import DEFAULT_WARMUP_RUNS, DEFAULT_BENCHMARK_ITERATIONS

logger = setup_logging(__name__)


class BenchmarkService:
    """
    Service for comprehensive model benchmarking
    """

    def __init__(self):
        """Initialize benchmark service"""
        self.inference_engine = TFLiteInferenceEngine()
        self.system_monitor = SystemMonitor()
        self.load_generator = LoadGenerator()

    def benchmark_model(
        self,
        model_path: Path,
        model_metadata: ModelMetadata,
        backend: str = "CPU",
        num_threads: int = 4,
        iterations: int = DEFAULT_BENCHMARK_ITERATIONS,
        warmup_runs: int = DEFAULT_WARMUP_RUNS,
        with_load: bool = False,
        cpu_load: float = 0,
        monitor_system: bool = True
    ) -> Dict:
        """
        Run comprehensive benchmark

        Args:
            model_path: Path to TFLite model
            model_metadata: Model metadata
            backend: Backend to use (CPU/GPU)
            num_threads: Number of threads
            iterations: Number of iterations
            warmup_runs: Number of warmup runs
            with_load: Whether to apply system load
            cpu_load: CPU load percentage if with_load is True
            monitor_system: Whether to monitor system metrics

        Returns:
            Benchmark results dictionary
        """
        try:
            logger.info(f"Starting benchmark: {model_path.name}")

            # Start system monitoring
            if monitor_system:
                self.system_monitor.start_monitoring()

            # Apply load if requested
            load_id = None
            if with_load and cpu_load > 0:
                load_id = self.load_generator.start_cpu_load(
                    load_percent=cpu_load,
                    duration=warmup_runs + iterations * 0.1  # Estimate duration
                )

            # Run benchmark using inference engine
            results = self.inference_engine.benchmark(
                model_path=model_path,
                model_metadata=model_metadata,
                backend=backend,
                num_threads=num_threads,
                iterations=iterations,
                warmup_runs=warmup_runs
            )

            # Stop load
            if load_id:
                self.load_generator.stop_load(load_id)

            # Get system metrics
            if monitor_system:
                system_metrics = self.system_monitor.stop_monitoring()
                results['system_metrics'] = system_metrics['aggregated']
                results['system_history'] = system_metrics['history']

            # Add model info
            results['model_id'] = model_metadata.id
            results['model_name'] = model_metadata.name
            results['model_size_mb'] = get_file_size_mb(model_path)
            results['variant'] = model_path.stem.split('_')[-1]

            logger.info(f"Benchmark completed: {results['mean_latency_ms']:.2f}ms")
            return results

        except Exception as e:
            logger.error(f"Benchmark failed: {str(e)}")
            raise

    def compare_variants(
        self,
        model_id: str,
        variant_paths: List[Path],
        model_metadata: ModelMetadata,
        backend: str = "CPU",
        iterations: int = 100
    ) -> Dict[str, Dict]:
        """
        Compare multiple model variants

        Args:
            model_id: Model identifier
            variant_paths: List of paths to variant models
            model_metadata: Model metadata
            backend: Backend to use
            iterations: Number of iterations per variant

        Returns:
            Dictionary mapping variant names to benchmark results
        """
        results = {}

        for variant_path in variant_paths:
            variant_name = variant_path.stem.split('_')[-1]
            logger.info(f"Benchmarking variant: {variant_name}")

            try:
                bench_results = self.benchmark_model(
                    model_path=variant_path,
                    model_metadata=model_metadata,
                    backend=backend,
                    iterations=iterations
                )
                results[variant_name] = bench_results

            except Exception as e:
                logger.error(f"Failed to benchmark {variant_name}: {str(e)}")
                results[variant_name] = {"error": str(e)}

        return results

    def benchmark_with_loads(
        self,
        model_path: Path,
        model_metadata: ModelMetadata,
        load_levels: List[float],
        backend: str = "CPU",
        iterations: int = 50
    ) -> Dict[str, Dict]:
        """
        Benchmark model under different load conditions

        Args:
            model_path: Path to TFLite model
            model_metadata: Model metadata
            load_levels: List of CPU load percentages to test
            backend: Backend to use
            iterations: Number of iterations per load level

        Returns:
            Dictionary mapping load levels to benchmark results
        """
        results = {}

        for load_level in load_levels:
            logger.info(f"Benchmarking with {load_level}% CPU load")

            try:
                bench_results = self.benchmark_model(
                    model_path=model_path,
                    model_metadata=model_metadata,
                    backend=backend,
                    iterations=iterations,
                    with_load=True,
                    cpu_load=load_level
                )
                results[f"{load_level}%"] = bench_results

            except Exception as e:
                logger.error(f"Failed to benchmark with {load_level}% load: {str(e)}")
                results[f"{load_level}%"] = {"error": str(e)}

        return results

    def get_system_info(self) -> Dict:
        """
        Get system information

        Returns:
            System info dictionary
        """
        return self.system_monitor.get_system_info()
