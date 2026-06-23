"""
Simulated Load Generator
Generate artificial CPU/GPU load for testing
"""
import time
import threading
import multiprocessing
from typing import Optional
import numpy as np

from utils import setup_logging
from config import MAX_LOAD_THREADS, MAX_CPU_LOAD_PERCENT, MAX_LOAD_DURATION

logger = setup_logging(__name__)


class LoadGenerator:
    """
    Generate simulated CPU/GPU load
    """

    def __init__(self):
        """Initialize load generator"""
        self.active_loads = {}
        self.lock = threading.Lock()

    def _cpu_load_worker(self, load_percent: float, duration: float, stop_event: threading.Event):
        """
        Worker function to generate CPU load

        Args:
            load_percent: Target CPU load percentage (0-100)
            duration: Duration in seconds
            stop_event: Event to signal stop
        """
        start_time = time.time()
        target_load = min(load_percent / 100.0, MAX_CPU_LOAD_PERCENT / 100.0)

        while not stop_event.is_set() and (time.time() - start_time) < duration:
            # Busy work period
            work_time = target_load * 0.1  # Work for this fraction of 100ms
            idle_time = (1.0 - target_load) * 0.1  # Idle for this fraction

            # Do some computation
            work_start = time.time()
            while (time.time() - work_start) < work_time:
                # Perform some CPU-intensive operation
                _ = np.random.rand(100, 100) @ np.random.rand(100, 100)

            # Sleep to achieve target load
            if idle_time > 0:
                time.sleep(idle_time)

    def start_cpu_load(
        self,
        load_percent: float,
        duration: float,
        num_threads: int = 2
    ) -> str:
        """
        Start generating CPU load

        Args:
            load_percent: Target CPU load percentage (0-100)
            duration: Duration in seconds
            num_threads: Number of threads to use

        Returns:
            Load ID
        """
        # Validate inputs
        load_percent = min(max(load_percent, 0), MAX_CPU_LOAD_PERCENT)
        duration = min(duration, MAX_LOAD_DURATION)
        num_threads = min(num_threads, MAX_LOAD_THREADS)

        load_id = f"cpu_load_{int(time.time())}"

        logger.info(f"Starting CPU load: {load_percent}% for {duration}s with {num_threads} threads")

        # Create stop event
        stop_event = threading.Event()

        # Start worker threads
        threads = []
        for _ in range(num_threads):
            thread = threading.Thread(
                target=self._cpu_load_worker,
                args=(load_percent, duration, stop_event),
                daemon=True
            )
            thread.start()
            threads.append(thread)

        # Store load info
        with self.lock:
            self.active_loads[load_id] = {
                "type": "cpu",
                "threads": threads,
                "stop_event": stop_event,
                "start_time": time.time(),
                "duration": duration,
                "load_percent": load_percent
            }

        # Schedule auto-stop
        def auto_stop():
            time.sleep(duration)
            self.stop_load(load_id)

        threading.Thread(target=auto_stop, daemon=True).start()

        return load_id

    def start_gpu_load(
        self,
        load_percent: float,
        duration: float
    ) -> str:
        """
        Start generating simulated GPU load
        Note: This is simulated as actual GPU load requires GPU access

        Args:
            load_percent: Target GPU load percentage (0-100)
            duration: Duration in seconds

        Returns:
            Load ID
        """
        load_id = f"gpu_load_{int(time.time())}"

        logger.info(f"Starting simulated GPU load: {load_percent}% for {duration}s")

        # For simulated GPU load, we just do matrix operations
        # In a real implementation with GPU access, this would use GPU computation
        stop_event = threading.Event()

        def gpu_worker():
            start_time = time.time()
            while not stop_event.is_set() and (time.time() - start_time) < duration:
                # Simulate GPU work with large matrix operations
                _ = np.random.rand(500, 500) @ np.random.rand(500, 500)
                time.sleep(0.01)

        thread = threading.Thread(target=gpu_worker, daemon=True)
        thread.start()

        with self.lock:
            self.active_loads[load_id] = {
                "type": "gpu",
                "threads": [thread],
                "stop_event": stop_event,
                "start_time": time.time(),
                "duration": duration,
                "load_percent": load_percent
            }

        # Schedule auto-stop
        def auto_stop():
            time.sleep(duration)
            self.stop_load(load_id)

        threading.Thread(target=auto_stop, daemon=True).start()

        return load_id

    def stop_load(self, load_id: str) -> bool:
        """
        Stop a running load

        Args:
            load_id: Load identifier

        Returns:
            True if load was stopped
        """
        with self.lock:
            if load_id not in self.active_loads:
                return False

            load_info = self.active_loads[load_id]
            load_info['stop_event'].set()

            # Wait for threads to finish
            for thread in load_info['threads']:
                thread.join(timeout=1.0)

            del self.active_loads[load_id]

        logger.info(f"Stopped load: {load_id}")
        return True

    def get_active_loads(self) -> dict:
        """
        Get information about active loads

        Returns:
            Dictionary of active loads
        """
        with self.lock:
            return {
                load_id: {
                    "type": info["type"],
                    "load_percent": info["load_percent"],
                    "duration": info["duration"],
                    "elapsed": time.time() - info["start_time"]
                }
                for load_id, info in self.active_loads.items()
            }

    def stop_all_loads(self):
        """Stop all active loads"""
        with self.lock:
            load_ids = list(self.active_loads.keys())

        for load_id in load_ids:
            self.stop_load(load_id)

        logger.info("All loads stopped")
