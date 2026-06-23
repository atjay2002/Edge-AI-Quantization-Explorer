"""
Configuration file for Edge AI Quantization Explorer
"""
import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent
MODELS_DIR = BASE_DIR / "models"
CONVERTED_MODELS_DIR = BASE_DIR / "converted_models"
UPLOADS_DIR = BASE_DIR / "uploads"
RESULTS_DIR = BASE_DIR / "results"
REPORTS_DIR = BASE_DIR / "reports"
LOGS_DIR = BASE_DIR / "logs"
DATABASE_DIR = BASE_DIR / "database"
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

# Create directories if they don't exist
for directory in [MODELS_DIR, CONVERTED_MODELS_DIR, UPLOADS_DIR, RESULTS_DIR,
                  REPORTS_DIR, LOGS_DIR, DATABASE_DIR, STATIC_DIR / "generated"]:
    directory.mkdir(parents=True, exist_ok=True)

# Flask configuration
FLASK_CONFIG = {
    "SECRET_KEY": os.environ.get("SECRET_KEY", "edge-ai-quantization-explorer-secret-key-2024"),
    "MAX_CONTENT_LENGTH": 500 * 1024 * 1024,  # 500MB max file size
    "UPLOAD_FOLDER": str(UPLOADS_DIR),
}

# Allowed file extensions
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg'}
ALLOWED_MODEL_EXTENSIONS = {'tflite', 'h5', 'pb'}

# Quantization options
QUANTIZATION_TYPES = {
    "fp32": "FP32 (Full Precision)",
    "fp16": "FP16 (Half Precision)",
    "dynamic": "Dynamic Range INT8",
    "int8": "Full Integer INT8"
}

# Database configuration
DATABASE_PATH = DATABASE_DIR / "experiments.db"

# Logging configuration
LOG_FILE = LOGS_DIR / "app.log"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_LEVEL = "INFO"

# System monitoring configuration
MONITOR_INTERVAL = 0.5  # seconds
TEMPERATURE_SOURCES = [
    "/sys/class/thermal/thermal_zone0/temp",
    "/sys/class/thermal/thermal_zone1/temp"
]

# Benchmark configuration
DEFAULT_WARMUP_RUNS = 5
DEFAULT_BENCHMARK_ITERATIONS = 100
MAX_BENCHMARK_ITERATIONS = 1000

# Model download configuration
MODEL_CACHE_DIR = MODELS_DIR
KERAS_MODELS_CACHE = str(MODELS_DIR / "keras")

# Thread configuration
MAX_LOAD_THREADS = 4
LOAD_THREAD_TIMEOUT = 300  # seconds

# Simulated load configuration
MAX_CPU_LOAD_PERCENT = 80  # Maximum allowed CPU load
MAX_LOAD_DURATION = 600  # Maximum load duration in seconds
