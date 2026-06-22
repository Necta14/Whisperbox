# GPU acceleration

Whisperbox routes work to one of three devices (Settings → **Acceleration → Device**):
**CPU**, **NVIDIA (CUDA)**, or **DirectML GPU**. If a GPU device can't be initialised, it falls back to
CPU automatically.

## NVIDIA — Faster-Whisper CUDA

CTranslate2 (the Faster-Whisper backend) has first-class **CUDA** support. This is the fastest path on
NVIDIA GPUs.

```powershell
# one-time, on an NVIDIA machine
runtime\python\python.exe -m pip install -r requirements-cuda.txt
```

Then Settings → Device → **NVIDIA (CUDA)**. Use `float16` or `int8_float16` compute type. Requires an
NVIDIA GPU and recent drivers; the libs above provide CUDA 12 cuBLAS + cuDNN 9.

## AMD (and any DX12 GPU) — Whisper-ONNX + DirectML

DirectML runs ONNX models on **any DirectX 12 GPU** — discrete **AMD Radeon**, NVIDIA, or Intel.
On discrete AMD it works well. Use an **ONNX** model (see [MODELS.md](MODELS.md)) and set
Device → **DirectML GPU**.

`onnxruntime-directml` (installed by default) provides the `DmlExecutionProvider`. The Settings page
shows the available providers so you can confirm DirectML is present.

## Intel Iris Xe (integrated)

- **Faster-Whisper** has no Intel-GPU backend → runs on the **CPU** (fast `int8`).
- **DirectML** technically runs on Iris Xe but, on 11th-gen parts, is documented to be **slower/less
  accurate than CPU** — so CPU `int8` is the default and recommended path here.

## Status

The NVIDIA/AMD paths are wired and route correctly, but were developed on an Intel laptop and are
**not yet benchmarked on discrete GPUs** — treat them as experimental. Benchmarks and fixes via PR are
very welcome (a future engine could add OpenVINO for Intel iGPU/NPU).
