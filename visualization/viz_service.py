"""
Visualization and Report Generation Service
Generate charts and reports from experiment data
"""
import json
from typing import List, Dict, Optional
from pathlib import Path
from datetime import datetime

from utils import setup_logging, format_timestamp, NumpyEncoder
from config import REPORTS_DIR, STATIC_DIR

logger = setup_logging(__name__)


class VisualizationService:
    """
    Service for generating visualizations and reports
    """

    def __init__(self):
        """Initialize visualization service"""
        self.charts_dir = STATIC_DIR / "generated"
        self.charts_dir.mkdir(parents=True, exist_ok=True)

    def generate_chart_data(
        self,
        chart_type: str,
        data: Dict,
        title: str
    ) -> Dict:
        """
        Generate Chart.js compatible chart data

        Args:
            chart_type: Chart type (bar, line, scatter, etc.)
            data: Chart data
            title: Chart title

        Returns:
            Chart.js configuration dictionary
        """
        return {
            "type": chart_type,
            "data": data,
            "options": {
                "responsive": True,
                "maintainAspectRatio": False,
                "plugins": {
                    "title": {
                        "display": True,
                        "text": title
                    },
                    "legend": {
                        "display": True
                    }
                }
            }
        }

    def create_latency_comparison_chart(
        self,
        benchmark_results: Dict[str, Dict]
    ) -> Dict:
        """
        Create latency comparison chart

        Args:
            benchmark_results: Dictionary of variant -> benchmark results

        Returns:
            Chart data
        """
        labels = []
        mean_latencies = []
        colors = {
            "fp32": "rgba(255, 99, 132, 0.8)",
            "fp16": "rgba(54, 162, 235, 0.8)",
            "dynamic": "rgba(255, 206, 86, 0.8)",
            "int8": "rgba(75, 192, 192, 0.8)"
        }

        for variant, results in benchmark_results.items():
            if "error" in results:
                continue
            labels.append(variant.upper())
            mean_latencies.append(results.get('mean_latency_ms', 0))

        data = {
            "labels": labels,
            "datasets": [{
                "label": "Mean Latency (ms)",
                "data": mean_latencies,
                "backgroundColor": [colors.get(v.lower(), "rgba(150, 150, 150, 0.8)")
                                   for v in labels],
                "borderColor": [c.replace('0.8', '1.0') for c in
                               [colors.get(v.lower(), "rgba(150, 150, 150, 0.8)")
                                for v in labels]],
                "borderWidth": 1
            }]
        }

        return self.generate_chart_data("bar", data, "Latency Comparison")

    def create_model_size_chart(
        self,
        benchmark_results: Dict[str, Dict]
    ) -> Dict:
        """
        Create model size comparison chart

        Args:
            benchmark_results: Dictionary of variant -> benchmark results

        Returns:
            Chart data
        """
        labels = []
        sizes = []

        for variant, results in benchmark_results.items():
            if "error" in results:
                continue
            labels.append(variant.upper())
            sizes.append(results.get('model_size_mb', 0))

        data = {
            "labels": labels,
            "datasets": [{
                "label": "Model Size (MB)",
                "data": sizes,
                "backgroundColor": "rgba(75, 192, 192, 0.8)",
                "borderColor": "rgba(75, 192, 192, 1)",
                "borderWidth": 1
            }]
        }

        return self.generate_chart_data("bar", data, "Model Size Comparison")

    def create_throughput_chart(
        self,
        benchmark_results: Dict[str, Dict]
    ) -> Dict:
        """
        Create throughput comparison chart

        Args:
            benchmark_results: Dictionary of variant -> benchmark results

        Returns:
            Chart data
        """
        labels = []
        throughputs = []

        for variant, results in benchmark_results.items():
            if "error" in results:
                continue
            labels.append(variant.upper())
            throughputs.append(results.get('throughput_fps', 0))

        data = {
            "labels": labels,
            "datasets": [{
                "label": "Throughput (FPS)",
                "data": throughputs,
                "backgroundColor": "rgba(153, 102, 255, 0.8)",
                "borderColor": "rgba(153, 102, 255, 1)",
                "borderWidth": 1
            }]
        }

        return self.generate_chart_data("bar", data, "Throughput Comparison")

    def create_system_metrics_chart(
        self,
        system_history: List[Dict],
        metric_name: str
    ) -> Dict:
        """
        Create time-series chart for system metrics

        Args:
            system_history: List of system metric samples
            metric_name: Metric to plot (cpu_percent, memory, temperature_c)

        Returns:
            Chart data
        """
        timestamps = []
        values = []

        for sample in system_history:
            timestamps.append(sample.get('timestamp', 0))
            if metric_name == 'memory':
                values.append(sample.get('memory', {}).get('percent', 0))
            elif metric_name == 'temperature_c':
                temp = sample.get('temperature_c')
                if temp is not None:
                    values.append(temp)
            else:
                values.append(sample.get(metric_name, 0))

        # Convert timestamps to relative seconds
        if timestamps:
            start_time = timestamps[0]
            timestamps = [(t - start_time) for t in timestamps]

        data = {
            "labels": [f"{t:.1f}s" for t in timestamps],
            "datasets": [{
                "label": metric_name.replace('_', ' ').title(),
                "data": values,
                "borderColor": "rgba(255, 99, 132, 1)",
                "backgroundColor": "rgba(255, 99, 132, 0.2)",
                "borderWidth": 2,
                "fill": True
            }]
        }

        return self.generate_chart_data("line", data,
                                       f"{metric_name.replace('_', ' ').title()} Over Time")

    def create_accuracy_latency_scatter(
        self,
        inference_results: List[Dict]
    ) -> Dict:
        """
        Create scatter plot of accuracy vs latency

        Args:
            inference_results: List of inference results

        Returns:
            Chart data
        """
        points = []

        for result in inference_results:
            if result.get('predictions'):
                top_confidence = result['predictions'][0]['confidence']
                latency = result.get('latency_ms', 0)
                points.append({
                    "x": latency,
                    "y": top_confidence * 100,
                    "label": result.get('variant', '')
                })

        data = {
            "datasets": [{
                "label": "Accuracy vs Latency",
                "data": points,
                "backgroundColor": "rgba(54, 162, 235, 0.8)",
                "borderColor": "rgba(54, 162, 235, 1)",
                "pointRadius": 6
            }]
        }

        chart_config = self.generate_chart_data("scatter", data, "Accuracy vs Latency")
        chart_config["options"]["scales"] = {
            "x": {"title": {"display": True, "text": "Latency (ms)"}},
            "y": {"title": {"display": True, "text": "Top-1 Confidence (%)"}}
        }

        return chart_config

    def generate_html_report(
        self,
        title: str,
        data: Dict,
        output_filename: Optional[str] = None
    ) -> Path:
        """
        Generate HTML report

        Args:
            title: Report title
            data: Report data
            output_filename: Optional output filename

        Returns:
            Path to generated report
        """
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"report_{timestamp}.html"

        output_path = REPORTS_DIR / output_filename

        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
        body {{ padding: 20px; }}
        .metric-card {{ margin: 10px 0; }}
        .chart-container {{ height: 400px; margin: 20px 0; }}
        pre {{ background: #f4f4f4; padding: 10px; border-radius: 5px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1 class="mb-4">{title}</h1>
        <p class="text-muted">Generated: {format_timestamp()}</p>

        <div class="row">
            <div class="col-12">
                <h2>Report Data</h2>
                <pre>{json.dumps(data, indent=2, cls=NumpyEncoder)}</pre>
            </div>
        </div>
    </div>
</body>
</html>
"""

        with open(output_path, 'w') as f:
            f.write(html_content)

        logger.info(f"HTML report generated: {output_path}")
        return output_path

    def export_csv_report(
        self,
        data: List[Dict],
        output_filename: Optional[str] = None
    ) -> Path:
        """
        Export data to CSV report

        Args:
            data: List of dictionaries to export
            output_filename: Optional output filename

        Returns:
            Path to generated CSV
        """
        import csv

        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"export_{timestamp}.csv"

        output_path = REPORTS_DIR / output_filename

        if not data:
            logger.warning("No data to export")
            return output_path

        with open(output_path, 'w', newline='') as csvfile:
            fieldnames = data[0].keys()
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)

        logger.info(f"CSV report generated: {output_path}")
        return output_path
