"""
Edge AI Quantization Explorer - Main Flask Application
A comprehensive tool for model quantization, benchmarking, and inference on edge devices
"""
import os
import json
from pathlib import Path
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for

from config import FLASK_CONFIG, UPLOADS_DIR, RESULTS_DIR
from model_registry import ModelRegistry, ModelType
from quantization import QuantizationService
from inference import TFLiteInferenceEngine
from benchmarking import BenchmarkService
from system_monitor import SystemMonitor, LoadGenerator
from database import DatabaseService
from visualization import VisualizationService
from utils import (
    setup_logging, allowed_image, allowed_model,
    save_json, load_json, get_file_size_mb, NumpyEncoder
)

# Initialize Flask app
app = Flask(__name__)
app.config.update(FLASK_CONFIG)

# Configure JSON encoding for Flask 3.0+
from flask.json.provider import DefaultJSONProvider

class CustomJSONProvider(DefaultJSONProvider):
    def default(self, obj):
        return NumpyEncoder().default(obj)

app.json = CustomJSONProvider(app)

# Initialize services
logger = setup_logging(__name__)
quantization_service = QuantizationService()
inference_engine = TFLiteInferenceEngine()
benchmark_service = BenchmarkService()
system_monitor = SystemMonitor()
load_generator = LoadGenerator()
database_service = DatabaseService()
visualization_service = VisualizationService()

# ============================================================================
# DASHBOARD ROUTES
# ============================================================================

@app.route('/')
def index():
    """Dashboard homepage"""
    # Get system info
    system_info = system_monitor.get_system_info()
    system_metrics = system_monitor.get_current_metrics()

    # Get available models
    models = ModelRegistry.get_all()

    # Get recent experiments
    recent_experiments = database_service.get_recent_experiments(limit=5)

    # Get database statistics
    db_stats = database_service.get_statistics()

    return render_template('index.html',
                         system_info=system_info,
                         system_metrics=system_metrics,
                         models=models,
                         recent_experiments=recent_experiments,
                         db_stats=db_stats)


@app.route('/system/status')
def system_status():
    """Get current system status (for real-time updates)"""
    metrics = system_monitor.get_current_metrics()
    return jsonify(metrics)


# ============================================================================
# MODEL SELECTION AND CONVERSION ROUTES
# ============================================================================

@app.route('/models')
def models_page():
    """Models selection page"""
    models = ModelRegistry.get_all()
    return render_template('models.html', models=models)


@app.route('/api/models')
def api_models():
    """Get all available models (API)"""
    models = ModelRegistry.get_all()
    models_data = []
    for model in models:
        models_data.append({
            "id": model.id,
            "name": model.name,
            "description": model.description,
            "type": model.model_type.value,
            "input_shape": model.input_shape,
            "size_mb": model.size_mb
        })
    return jsonify(models_data)


@app.route('/api/models/<model_id>')
def api_model_detail(model_id):
    """Get model details"""
    model = ModelRegistry.get(model_id)
    if not model:
        return jsonify({"error": "Model not found"}), 404

    # Get available variants
    variants = quantization_service.get_available_variants(model_id)

    return jsonify({
        "id": model.id,
        "name": model.name,
        "description": model.description,
        "type": model.model_type.value,
        "source": model.source.value,
        "input_shape": model.input_shape,
        "output_classes": model.output_classes,
        "variants": variants
    })


@app.route('/api/models/<model_id>/convert', methods=['POST'])
def convert_model(model_id):
    """Convert model to TFLite variants"""
    data = request.get_json()
    variants = data.get('variants', ['fp32', 'fp16', 'dynamic', 'int8'])

    # Start conversion in background
    quantization_service.convert_model_async(model_id, variants)

    return jsonify({"status": "started", "model_id": model_id})


@app.route('/api/models/<model_id>/conversion-status')
def conversion_status(model_id):
    """Get conversion status"""
    status = quantization_service.get_conversion_status(model_id)
    if status is None:
        return jsonify({"status": "not_started"})
    return jsonify(status)


# ============================================================================
# INFERENCE ROUTES
# ============================================================================

@app.route('/inference')
def inference_page():
    """Inference page"""
    models = ModelRegistry.get_all()
    return render_template('inference.html', models=models)


@app.route('/api/inference', methods=['POST'])
def run_inference():
    """Run inference on uploaded image"""
    try:
        # Check if image was uploaded
        if 'image' not in request.files:
            return jsonify({"error": "No image provided"}), 400

        file = request.files['image']
        if file.filename == '':
            return jsonify({"error": "No image selected"}), 400

        if not allowed_image(file.filename):
            return jsonify({"error": "Invalid file type"}), 400

        # Get parameters
        model_id = request.form.get('model_id')
        variant = request.form.get('variant', 'fp32')
        backend = request.form.get('backend', 'CPU')
        num_threads = int(request.form.get('num_threads', 4))
        monitor_system = request.form.get('monitor_system', 'false').lower() == 'true'

        # Get model metadata
        model_metadata = ModelRegistry.get(model_id)
        if not model_metadata:
            return jsonify({"error": "Model not found"}), 404

        # Save uploaded image
        filename = secure_filename(file.filename)
        image_path = UPLOADS_DIR / filename
        file.save(image_path)

        # Get model path
        model_path = quantization_service.get_variant_path(model_id, variant)
        if not model_path.exists():
            return jsonify({"error": f"Model variant {variant} not found. Please convert the model first."}), 404

        # Run inference
        result = inference_engine.predict(
            model_path=model_path,
            image_path=image_path,
            model_metadata=model_metadata,
            backend=backend,
            num_threads=num_threads,
            top_k=5,
            monitor_system=monitor_system
        )

        # Save result
        result_data = result.to_dict()
        result_filename = f"result_{model_id}_{variant}_{int(result_data['latency_ms'])}.json"
        save_json(result_data, RESULTS_DIR / result_filename)

        # Save to database
        database_service.add_experiment(
            model_id=model_id,
            model_name=model_metadata.name,
            variant=variant,
            backend=backend,
            latency_ms=result.latency_ms,
            predictions=result_data['predictions'],
            system_metrics=result.system_metrics
        )

        # Add image path to response
        result_data['image_path'] = str(image_path)

        return jsonify(result_data)

    except Exception as e:
        logger.error(f"Inference error: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# COMPARISON ROUTES
# ============================================================================

@app.route('/comparison')
def comparison_page():
    """Comparison page"""
    models = ModelRegistry.get_all()
    return render_template('comparison.html', models=models)


@app.route('/api/comparison', methods=['POST'])
def run_comparison():
    """Run inference comparison across variants"""
    try:
        # Check if image was uploaded
        if 'image' not in request.files:
            return jsonify({"error": "No image provided"}), 400

        file = request.files['image']
        if file.filename == '' or not allowed_image(file.filename):
            return jsonify({"error": "Invalid image"}), 400

        # Get parameters
        model_id = request.form.get('model_id')
        variants = request.form.getlist('variants[]')
        backend = request.form.get('backend', 'CPU')

        # Get model metadata
        model_metadata = ModelRegistry.get(model_id)
        if not model_metadata:
            return jsonify({"error": "Model not found"}), 404

        # Save uploaded image
        filename = secure_filename(file.filename)
        image_path = UPLOADS_DIR / filename
        file.save(image_path)

        # Run inference on each variant
        results = {}
        for variant in variants:
            model_path = quantization_service.get_variant_path(model_id, variant)
            if not model_path.exists():
                results[variant] = {"error": "Variant not found"}
                continue

            try:
                result = inference_engine.predict(
                    model_path=model_path,
                    image_path=image_path,
                    model_metadata=model_metadata,
                    backend=backend,
                    monitor_system=True
                )
                results[variant] = result.to_dict()
            except Exception as e:
                results[variant] = {"error": str(e)}

        # Generate visualization
        chart_data = visualization_service.create_latency_comparison_chart(results)

        return jsonify({
            "results": results,
            "chart_data": chart_data
        })

    except Exception as e:
        logger.error(f"Comparison error: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# BENCHMARKING ROUTES
# ============================================================================

@app.route('/benchmark')
def benchmark_page():
    """Benchmarking page"""
    models = ModelRegistry.get_all()
    return render_template('benchmark.html', models=models)


@app.route('/api/benchmark', methods=['POST'])
def run_benchmark():
    """Run model benchmark"""
    try:
        data = request.get_json()

        model_id = data.get('model_id')
        variant = data.get('variant', 'fp32')
        backend = data.get('backend', 'CPU')
        iterations = int(data.get('iterations', 100))
        num_threads = int(data.get('num_threads', 4))

        # Get model metadata
        model_metadata = ModelRegistry.get(model_id)
        if not model_metadata:
            return jsonify({"error": "Model not found"}), 404

        # Get model path
        model_path = quantization_service.get_variant_path(model_id, variant)
        if not model_path.exists():
            return jsonify({"error": "Variant not found"}), 404

        # Run benchmark
        results = benchmark_service.benchmark_model(
            model_path=model_path,
            model_metadata=model_metadata,
            backend=backend,
            num_threads=num_threads,
            iterations=iterations,
            monitor_system=True
        )

        # Save to database
        database_service.add_benchmark(
            model_id=model_id,
            model_name=model_metadata.name,
            variant=variant,
            backend=backend,
            iterations=iterations,
            mean_latency_ms=results['mean_latency_ms'],
            median_latency_ms=results['median_latency_ms'],
            std_latency_ms=results['std_latency_ms'],
            throughput_fps=results['throughput_fps'],
            model_size_mb=results['model_size_mb'],
            system_metrics=results.get('system_metrics')
        )

        return jsonify(results)

    except Exception as e:
        logger.error(f"Benchmark error: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/benchmark/compare', methods=['POST'])
def benchmark_compare():
    """Benchmark and compare variants"""
    try:
        data = request.get_json()

        model_id = data.get('model_id')
        variants = data.get('variants', ['fp32', 'fp16', 'dynamic', 'int8'])
        backend = data.get('backend', 'CPU')
        iterations = int(data.get('iterations', 50))

        # Get model metadata
        model_metadata = ModelRegistry.get(model_id)
        if not model_metadata:
            return jsonify({"error": "Model not found"}), 404

        # Get variant paths
        variant_paths = []
        for variant in variants:
            path = quantization_service.get_variant_path(model_id, variant)
            if path.exists():
                variant_paths.append(path)

        if not variant_paths:
            return jsonify({"error": "No variants available"}), 404

        # Run comparison
        results = benchmark_service.compare_variants(
            model_id=model_id,
            variant_paths=variant_paths,
            model_metadata=model_metadata,
            backend=backend,
            iterations=iterations
        )

        # Generate charts
        latency_chart = visualization_service.create_latency_comparison_chart(results)
        size_chart = visualization_service.create_model_size_chart(results)
        throughput_chart = visualization_service.create_throughput_chart(results)

        return jsonify({
            "results": results,
            "charts": {
                "latency": latency_chart,
                "size": size_chart,
                "throughput": throughput_chart
            }
        })

    except Exception as e:
        logger.error(f"Benchmark comparison error: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# SYSTEM MONITORING AND LOAD ROUTES
# ============================================================================

@app.route('/api/load/start', methods=['POST'])
def start_load():
    """Start simulated system load"""
    try:
        data = request.get_json()

        load_type = data.get('type', 'cpu')
        load_percent = float(data.get('load_percent', 50))
        duration = float(data.get('duration', 60))

        if load_type == 'cpu':
            load_id = load_generator.start_cpu_load(load_percent, duration)
        elif load_type == 'gpu':
            load_id = load_generator.start_gpu_load(load_percent, duration)
        else:
            return jsonify({"error": "Invalid load type"}), 400

        return jsonify({"load_id": load_id, "status": "started"})

    except Exception as e:
        logger.error(f"Load start error: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/load/stop/<load_id>', methods=['POST'])
def stop_load(load_id):
    """Stop running load"""
    success = load_generator.stop_load(load_id)
    if success:
        return jsonify({"status": "stopped"})
    return jsonify({"error": "Load not found"}), 404


@app.route('/api/load/active')
def active_loads():
    """Get active loads"""
    loads = load_generator.get_active_loads()
    return jsonify(loads)


# ============================================================================
# EXPERIMENT TRACKING ROUTES
# ============================================================================

@app.route('/experiments')
def experiments_page():
    """Experiments tracking page"""
    experiments = database_service.get_recent_experiments(limit=50)
    benchmarks = database_service.get_recent_benchmarks(limit=50)
    stats = database_service.get_statistics()

    return render_template('experiments.html',
                         experiments=experiments,
                         benchmarks=benchmarks,
                         stats=stats)


@app.route('/api/experiments')
def api_experiments():
    """Get experiments (API)"""
    limit = request.args.get('limit', 50, type=int)
    experiments = database_service.get_recent_experiments(limit=limit)
    return jsonify(experiments)


@app.route('/api/benchmarks')
def api_benchmarks():
    """Get benchmarks (API)"""
    limit = request.args.get('limit', 50, type=int)
    benchmarks = database_service.get_recent_benchmarks(limit=limit)
    return jsonify(benchmarks)


# ============================================================================
# REPORT GENERATION ROUTES
# ============================================================================

@app.route('/api/reports/generate', methods=['POST'])
def generate_report():
    """Generate report"""
    try:
        data = request.get_json()

        report_type = data.get('type', 'html')
        table = data.get('table', 'experiments')

        if report_type == 'csv':
            # Export to CSV
            success = database_service.export_to_csv(
                table=table,
                output_path=Path(f"reports/{table}_export.csv")
            )
            if success:
                return jsonify({"status": "success", "file": f"{table}_export.csv"})
        else:
            # Generate HTML report
            if table == 'experiments':
                data_list = database_service.get_recent_experiments(limit=100)
            else:
                data_list = database_service.get_recent_benchmarks(limit=100)

            report_path = visualization_service.generate_html_report(
                title=f"{table.title()} Report",
                data=data_list
            )
            return jsonify({"status": "success", "file": report_path.name})

        return jsonify({"error": "Report generation failed"}), 500

    except Exception as e:
        logger.error(f"Report generation error: {str(e)}")
        return jsonify({"error": str(e)}), 500


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal error: {str(error)}")
    return jsonify({"error": "Internal server error"}), 500


# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    logger.info("Starting Edge AI Quantization Explorer")
    logger.info(f"Dashboard will be available at http://0.0.0.0:5000")

    app.run(
        host='0.0.0.0',
        port=505050,
        debug=False,
        threaded=True
    )
