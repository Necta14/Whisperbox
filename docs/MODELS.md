# Models

Whisperbox bundles **no** models — you supply your own folder. The **Models** page has a dropdown of
every official variant to help you map a folder, then validates it.

## Faster-Whisper (easiest, recommended)

Ready-made CTranslate2 models on Hugging Face under `Systran/faster-whisper-*`:

| Variant | Repo |
|---|---|
| tiny / base / small / medium | `Systran/faster-whisper-<size>` |
| large-v3 | `Systran/faster-whisper-large-v3` |
| large-v3-turbo | `Systran/faster-whisper-large-v3` (turbo builds vary) |

**In-app:** Models → pick a variant → **Download selected (Faster-Whisper)**.
**Manual:** download the folder and **Browse…** to it.

A valid Faster-Whisper folder contains:
```
model.bin   config.json   tokenizer.json   vocabulary.* (json/txt)
```

## Whisper-ONNX (for the DirectML GPU path)

ONNX builds are less commonly distributed and usually need **exporting**. Options:

- 🤗 **Optimum**: `optimum-cli export onnx --model openai/whisper-small <out_dir>`
- Microsoft **Olive** Whisper example (adds quantization/optimization).

Install the export extras once, then export:
```powershell
runtime\python\python.exe -m pip install -r requirements-export.txt
runtime\python\python.exe -m optimum.commands.optimum_cli export onnx --model openai/whisper-small models\whisper-small-onnx
```

A valid ONNX folder contains:
```
encoder_model*.onnx   decoder_model*.onnx   config.json
```

## Choosing a size

| Size | Params | Speed (CPU) | Quality |
|---|---|---|---|
| tiny / base | 39M / 74M | fastest | rough |
| small | 244M | fast | good (nice default) |
| medium | 769M | slower | better |
| large-v3 | 1550M | slowest | best |
| large-v3-turbo | 809M | fast-ish | near-large |

For subtitles, `small` is a good balance; `medium`/`large-v3` for maximum accuracy.
The **VRAM gauge** estimates memory for the selected size + dtype + beam.
