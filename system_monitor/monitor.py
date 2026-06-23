"""
System Monitoring Service
Real-time monitoring of CPU, RAM, and temperature
"""
import time
import threading
from typing import Dict, List, Optional
from pathlib import Path
import psutil

from utils import setup_logging, safe_division
from config import MONITOR_INTERVAL, TEMPERATURE_SOURCES

logger = setup_logging(__name__)


class SystemMonitor:
    """
    Monitor system resources in real-time
    """

    def __init__(self):
        """Initialize system monitor"""
        self.monitoring = False
        self.monitor_thread = None
        self.metrics_history: List[Dict] = []
        self.lock = threading.Lock()

    def get_cpu_percent(self) -> float:
        """
        Get current CPU usage percentage

        Returns:
            CPU usage percentage
        """
        return psutil.cpu_percent(interval=0.1)

    def get_memory_info(self) -> Dict[str, float]:
        """
        Get memory usage information

        Returns:
            Dictionary with memory metrics
        """
        mem = psutil.virtual_memory()
        return {
            "total_mb": mem.total / (1024 * 1024),
            "used_mb": mem.used / (1024 * 1024),
            "available_mb": mem.available / (1024 * 1024),
            "percent": mem.percent
        }

    def get_temperature(self) -> Optional[float]:
        """
        Get CPU temperature

        Returns:
            Temperature in Celsius or None if not available
        """
        # Try reading from thermal zones
        for temp_source in TEMPERATURE_SOURCES:
            temp_path = Path(temp_source)
            if temp_path.exists():
                try:
                    with open(temp_path, 'r') as f:
                        temp_raw = f.read().strip()
                        # Temperature is typically in millidegrees
                        temp_c = float(temp_raw) / 1000.0
                        if 0 < temp_c < 150:  # Sanity check
                            return temp_c
                except Exception as e:
                    logger.debug(f"Failed to read temperature from {temp_source}: {e}")
                    continue

        # Try psutil sensors_temperatures (if available)
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                # Get first available temperature
                for name, entries in temps.items():
                    if entries:
                        return entries[0].current
        except (AttributeError, Exception) as e:
            logger.debug(f"psutil temperature not available: {e}")

        return None

    def get_current_metrics(self) -> Dict:
        """
        Get current system metrics

        Returns:
            Dictionary with current metrics
        """
        return {
            "timestamp": time.time(),
            "cpu_percent": self.get_cpu_percent(),
            "memory": self.get_memory_info(),
            "temperature_c": self.get_temperature()
        }

    def start_monitoring(self, duration: Optional[float] = None):
        """
        Start monitoring system metrics

        Args:
            duration: Optional duration in seconds (None for continuous)
        """
        with self.lock:
            if self.monitoring:
                logger.warning("Monitoring already active")
                return

            self.monitoring = True
            self.metrics_history = []

        def monitor_loop():
            start_time = time.time()
            while self.monitoring:
                if duration and (time.time() - start_time) > duration:
                    break

                metrics = self.get_current_metrics()
                with self.lock:
                    self.metrics_history.append(metrics)

                time.sleep(MONITOR_INTERVAL)

            self.monitoring = False

        self.monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("System monitoring started")

    def stop_monitoring(self) -> Dict:
        """
        Stop monitoring and return aggregated metrics

        Returns:
            Dictionary with aggregated metrics
        """
        self.monitoring = False

        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)

        with self.lock:
            if not self.metrics_history:
                return {}

            cpu_values = [m['cpu_percent'] for m in self.metrics_history]
            mem_values = [m['memory']['percent'] for m in self.metrics_history]
            temp_values = [m['temperature_c'] for m in self.metrics_history
                          if m['temperature_c'] is not None]

            aggregated = {
                "cpu_mean": sum(cpu_values) / len(cpu_values) if cpu_values else 0,
                "cpu_max": max(cpu_values) if cpu_values else 0,
                "memory_mean": sum(mem_values) / len(mem_values) if mem_values else 0,
                "memory_max": max(mem_values) if mem_values else 0,
                "temperature_mean": sum(temp_values) / len(temp_values) if temp_values else None,
                "temperature_max": max(temp_values) if temp_values else None,
                "samples": len(self.metrics_history)
            }

            history = self.metrics_history.copy()
            self.metrics_history = []

        logger.info("System monitoring stopped")
        return {
            "aggregated": aggregated,
            "history": history
        }

    def get_system_info(self) -> Dict:
        """
        Get static system information

        Returns:
            Dictionary with system info
        """
        cpu_freq = psutil.cpu_freq()

        info = {
            "cpu_count": psutil.cpu_count(logical=False),
            "cpu_count_logical": psutil.cpu_count(logical=True),
            "cpu_freq_mhz": cpu_freq.current if cpu_freq else None,
            "memory_total_mb": psutil.virtual_memory().total / (1024 * 1024),
            "platform": "RUBIK Pi 3"
        }

        return info
