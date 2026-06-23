# Quick Start Guide - Edge AI Quantization Explorer

## Installation (5 minutes)

1. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Start the application:**
   ```bash
   ./run.sh
   # or
   python3 app.py
   ```

3. **Access the dashboard:**
   Open browser: http://localhost:5000 (or http://DEVICE_IP:5000)

## First-Time Usage (10 minutes)

### Step 1: Convert a Model (5 min)
1. Go to "Models" page
2. Click "Convert Model" on MobileNetV2
3. Select all variants (FP32, FP16, Dynamic, INT8)
4. Wait for conversion (progress bar shows status)

### Step 2: Run Inference (2 min)
1. Go to "Inference" page
2. Select MobileNetV2 and FP32 variant
3. Upload a test image (any JPEG/PNG)
4. Click "Run Inference"
5. View predictions and latency

### Step 3: Compare Variants (3 min)
1. Go to "Compare" page
2. Select MobileNetV2
3. Check all variants
4. Upload same test image
5. View comparison chart

## Common Commands

**Start server:**
```bash
python3 app.py
```

**Access via SSH tunnel:**
```bash
ssh -L 5000:localhost:5000 user@device-ip
```

**Check logs:**
```bash
tail -f logs/app.log
```

**Export experiments:**
Visit http://localhost:5000/experiments and click "Export CSV"

## Default Settings

- **Port:** 5000
- **Host:** 0.0.0.0 (accessible from network)
- **Threads:** 4 (adjust in inference/benchmark forms)
- **Benchmark iterations:** 100

## Troubleshooting Quick Fixes

**Port already in use:**
```bash
# Kill existing process
pkill -f "python3 app.py"
# Or change port in app.py
```

**Out of memory:**
- Convert one variant at a time
- Use MobileNetV2 instead of InceptionV3
- Close other applications

**Slow conversion:**
- This is normal on edge devices
- Conversion is one-time (variants are cached)
- First conversion: 3-5 min per model

## Performance Tips

1. Use INT8 for best edge performance
2. Set threads = number of CPU cores
3. Smaller input size = faster inference
4. Enable system monitoring to track resource usage

## File Locations

- **Models:** `converted_models/`
- **Results:** `results/`
- **Database:** `database/experiments.db`
- **Logs:** `logs/app.log`
- **Uploads:** `uploads/`

Enjoy exploring Edge AI! 🚀
