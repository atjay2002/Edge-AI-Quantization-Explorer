#!/bin/bash
# Verification script for Edge AI Quantization Explorer

echo "================================================"
echo "  Edge AI Quantization Explorer"
echo "  Project Verification"
echo "================================================"
echo ""

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1)
echo "✓ $python_version"
echo ""

# Check directory structure
echo "Checking directory structure..."
required_dirs=(
    "models" "converted_models" "uploads" "results" "reports"
    "logs" "database" "static" "templates"
    "quantization" "inference" "benchmarking" "system_monitor"
    "database" "visualization" "utils" "model_registry"
)

all_dirs_exist=true
for dir in "${required_dirs[@]}"; do
    if [ -d "$dir" ]; then
        echo "✓ $dir/"
    else
        echo "✗ $dir/ - MISSING"
        all_dirs_exist=false
    fi
done
echo ""

# Check core files
echo "Checking core files..."
required_files=(
    "app.py" "config.py" "requirements.txt" "README.md"
    "run.sh" "QUICKSTART.md"
)

all_files_exist=true
for file in "${required_files[@]}"; do
    if [ -f "$file" ]; then
        echo "✓ $file"
    else
        echo "✗ $file - MISSING"
        all_files_exist=false
    fi
done
echo ""

# Check Python modules
echo "Checking Python modules..."
modules=(
    "quantization/quantization_service.py"
    "inference/inference_engine.py"
    "benchmarking/benchmark_service.py"
    "system_monitor/monitor.py"
    "database/db_service.py"
    "visualization/viz_service.py"
)

for module in "${modules[@]}"; do
    if [ -f "$module" ]; then
        echo "✓ $module"
    else
        echo "✗ $module - MISSING"
    fi
done
echo ""

# Check templates
echo "Checking HTML templates..."
templates=(
    "templates/base.html"
    "templates/index.html"
    "templates/models.html"
    "templates/inference.html"
    "templates/comparison.html"
    "templates/benchmark.html"
    "templates/experiments.html"
)

for template in "${templates[@]}"; do
    if [ -f "$template" ]; then
        echo "✓ $template"
    else
        echo "✗ $template - MISSING"
    fi
done
echo ""

# Summary
echo "================================================"
if [ "$all_dirs_exist" = true ] && [ "$all_files_exist" = true ]; then
    echo "✓ All checks passed!"
    echo ""
    echo "Next steps:"
    echo "1. Install dependencies: pip install -r requirements.txt"
    echo "2. Run the application: ./run.sh"
    echo "3. Open browser: http://localhost:5000"
else
    echo "⚠ Some checks failed. Please review the output above."
fi
echo "================================================"
