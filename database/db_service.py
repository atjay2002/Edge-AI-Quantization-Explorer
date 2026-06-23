"""
Database Service for Experiment Tracking
SQLite-based storage for inference and benchmark results
"""
import sqlite3
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path
import json

from utils import setup_logging
from config import DATABASE_PATH

logger = setup_logging(__name__)


class DatabaseService:
    """
    Service for storing and retrieving experiment data
    """

    def __init__(self, db_path: Path = DATABASE_PATH):
        """
        Initialize database service

        Args:
            db_path: Path to SQLite database
        """
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_database()

    def _init_database(self):
        """Initialize database schema"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Experiments table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS experiments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_id TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    variant TEXT NOT NULL,
                    backend TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    latency_ms REAL,
                    cpu_usage REAL,
                    memory_usage REAL,
                    temperature_c REAL,
                    predictions TEXT,
                    system_metrics TEXT,
                    notes TEXT
                )
            ''')

            # Benchmarks table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS benchmarks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_id TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    variant TEXT NOT NULL,
                    backend TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    iterations INTEGER,
                    mean_latency_ms REAL,
                    median_latency_ms REAL,
                    std_latency_ms REAL,
                    throughput_fps REAL,
                    model_size_mb REAL,
                    system_metrics TEXT,
                    notes TEXT
                )
            ''')

            # Models table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS models (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_id TEXT UNIQUE NOT NULL,
                    model_name TEXT NOT NULL,
                    model_type TEXT,
                    source TEXT,
                    added_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    metadata TEXT
                )
            ''')

            conn.commit()
            logger.info("Database initialized")

    def add_experiment(
        self,
        model_id: str,
        model_name: str,
        variant: str,
        backend: str,
        latency_ms: float,
        predictions: Optional[List] = None,
        system_metrics: Optional[Dict] = None,
        notes: Optional[str] = None
    ) -> int:
        """
        Add experiment result

        Args:
            model_id: Model identifier
            model_name: Model name
            variant: Quantization variant
            backend: Backend used
            latency_ms: Inference latency
            predictions: Prediction results
            system_metrics: System metrics during inference
            notes: Optional notes

        Returns:
            Experiment ID
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cpu_usage = None
            memory_usage = None
            temperature = None

            if system_metrics:
                cpu_usage = system_metrics.get('cpu_mean')
                memory_usage = system_metrics.get('memory_mean')
                temperature = system_metrics.get('temperature_mean')

            cursor.execute('''
                INSERT INTO experiments (
                    model_id, model_name, variant, backend, latency_ms,
                    cpu_usage, memory_usage, temperature_c,
                    predictions, system_metrics, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                model_id, model_name, variant, backend, latency_ms,
                cpu_usage, memory_usage, temperature,
                json.dumps(predictions) if predictions else None,
                json.dumps(system_metrics) if system_metrics else None,
                notes
            ))

            conn.commit()
            experiment_id = cursor.lastrowid
            logger.info(f"Added experiment: ID={experiment_id}")
            return experiment_id

    def add_benchmark(
        self,
        model_id: str,
        model_name: str,
        variant: str,
        backend: str,
        iterations: int,
        mean_latency_ms: float,
        median_latency_ms: float,
        std_latency_ms: float,
        throughput_fps: float,
        model_size_mb: float,
        system_metrics: Optional[Dict] = None,
        notes: Optional[str] = None
    ) -> int:
        """
        Add benchmark result

        Args:
            model_id: Model identifier
            model_name: Model name
            variant: Quantization variant
            backend: Backend used
            iterations: Number of iterations
            mean_latency_ms: Mean latency
            median_latency_ms: Median latency
            std_latency_ms: Standard deviation
            throughput_fps: Throughput in FPS
            model_size_mb: Model size in MB
            system_metrics: System metrics during benchmark
            notes: Optional notes

        Returns:
            Benchmark ID
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute('''
                INSERT INTO benchmarks (
                    model_id, model_name, variant, backend, iterations,
                    mean_latency_ms, median_latency_ms, std_latency_ms,
                    throughput_fps, model_size_mb, system_metrics, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                model_id, model_name, variant, backend, iterations,
                mean_latency_ms, median_latency_ms, std_latency_ms,
                throughput_fps, model_size_mb,
                json.dumps(system_metrics) if system_metrics else None,
                notes
            ))

            conn.commit()
            benchmark_id = cursor.lastrowid
            logger.info(f"Added benchmark: ID={benchmark_id}")
            return benchmark_id

    def get_recent_experiments(self, limit: int = 10) -> List[Dict]:
        """
        Get recent experiments

        Args:
            limit: Maximum number of results

        Returns:
            List of experiment dictionaries
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute('''
                SELECT * FROM experiments
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (limit,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_recent_benchmarks(self, limit: int = 10) -> List[Dict]:
        """
        Get recent benchmarks

        Args:
            limit: Maximum number of results

        Returns:
            List of benchmark dictionaries
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute('''
                SELECT * FROM benchmarks
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (limit,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_experiments_by_model(self, model_id: str) -> List[Dict]:
        """
        Get all experiments for a specific model

        Args:
            model_id: Model identifier

        Returns:
            List of experiment dictionaries
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute('''
                SELECT * FROM experiments
                WHERE model_id = ?
                ORDER BY timestamp DESC
            ''', (model_id,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_benchmarks_by_model(self, model_id: str) -> List[Dict]:
        """
        Get all benchmarks for a specific model

        Args:
            model_id: Model identifier

        Returns:
            List of benchmark dictionaries
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute('''
                SELECT * FROM benchmarks
                WHERE model_id = ?
                ORDER BY timestamp DESC
            ''', (model_id,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_statistics(self) -> Dict:
        """
        Get database statistics

        Returns:
            Statistics dictionary
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute('SELECT COUNT(*) FROM experiments')
            total_experiments = cursor.fetchone()[0]

            cursor.execute('SELECT COUNT(*) FROM benchmarks')
            total_benchmarks = cursor.fetchone()[0]

            cursor.execute('SELECT COUNT(DISTINCT model_id) FROM experiments')
            unique_models = cursor.fetchone()[0]

            return {
                "total_experiments": total_experiments,
                "total_benchmarks": total_benchmarks,
                "unique_models": unique_models
            }

    def export_to_csv(self, table: str, output_path: Path) -> bool:
        """
        Export table data to CSV

        Args:
            table: Table name (experiments or benchmarks)
            output_path: Output CSV path

        Returns:
            True if export successful
        """
        try:
            import csv

            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                cursor.execute(f'SELECT * FROM {table}')
                rows = cursor.fetchall()

                if not rows:
                    logger.warning(f"No data to export from {table}")
                    return False

                with open(output_path, 'w', newline='') as csvfile:
                    writer = csv.DictWriter(csvfile, fieldnames=rows[0].keys())
                    writer.writeheader()
                    for row in rows:
                        writer.writerow(dict(row))

                logger.info(f"Exported {len(rows)} rows to {output_path}")
                return True

        except Exception as e:
            logger.error(f"Export failed: {str(e)}")
            return False
