# Edge AI Quantization Explorer

A lightweight offline platform for TensorFlow Lite model quantization, benchmarking, inference evaluation, and system monitoring on resource-constrained edge devices.

The project is designed for ARM-based edge platforms such as RUBIK Pi 3 and enables developers to evaluate the trade-offs between model accuracy, latency, memory usage, and model size across different quantization techniques.

## Key Features

* TensorFlow Lite model optimization
* FP32, FP16, Dynamic INT8, and Full INT8 quantization
* Real-time inference benchmarking
* System resource monitoring (CPU, RAM, Temperature)
* Experiment tracking with SQLite
* Interactive dashboards and visualizations
* CSV and HTML report generation
* Fully offline operation
* Optimized for low-resource edge hardware

## Supported Models

* MobileNetV2
* EfficientNet Lite
* InceptionV3

## Target Platform

* RUBIK Pi 3
* ARM64 Linux systems
* TensorFlow Lite runtime

## Project Status

This project is a functional prototype and research platform for Edge AI performance analysis and quantization experimentation. It is intended for development, testing, benchmarking, and educational purposes.

