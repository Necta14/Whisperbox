# Architecture

Whisperbox is layered so the UI never cares which engine ran, and the engines never touch Qt.

```
              ┌─────────────────────────── app/ui (PySide6 + qfluentwidgets) ───────────────────────────┐
              │  main_window · pages/{transcribe,models,settings,about} · widgets/{drop,vram,log}         │
              └───────────────┬───────────────────────────────────────────────────────────┬──────────────┘
                              │ AppState (config + signals)                                │ t()  (app/i18n)
                              ▼                                                            ▼
        app/core/transcription_service.py  ── QThread worker, progress/segment/finished/error signals
                              │
        ┌─────────────────────┼───────────────────────────────────────────────┐
        ▼                     ▼                                                 ▼
 audio_processing      inference/engine_factory ─▶ InferenceEngine        exporters/
 (FFmpeg → 16k wav)      ├ faster_whisper_engine (CPU int8 / CUDA)         ├ txt_exporter (plain/ts/compact)
 model_manager          └ onnx_directml_engine (DirectML EP)              ├ srt_segmenter (optimizer)
 model_catalog                                                            ├ srt_exporter
 vram_estimator                                                           └ vtt_exporter
```

## Key contracts

- **`InferenceEngine.transcribe(wav, options) -> (header, Iterator[Segment])`**
  (`app/core/inference/base_engine.py`). `Segment` carries word-level timestamps; the header carries
  detected language + duration so the UI can show real progress.
- **`engine_factory.create_engine(family, model_path, compute_type, device, cpu_threads)`** picks the
  backend and degrades gracefully (e.g. `directml` on Faster-Whisper → CPU; CUDA init failure → CPU).
- **`srt_segmenter.optimize(segments, opts) -> list[Cue]`** is pure and unit-tested — it turns
  word timestamps into clean subtitle cues (no mid-word cuts, ≤2 lines, reading-speed/timing rules).
  Both the SRT and VTT exporters reuse it.
- **`vram_estimator.estimate(...)`** is a documented heuristic (weights + KV·beam + activations +
  overhead) compared against shared-VRAM (GPU) or system RAM (CPU).

## Threading

The UI thread stays responsive: `TranscriptionWorker` (a `QThread`) runs extract → load → stream →
export and emits Qt signals. Segments stream into the log live; the run is cancellable between segments.

## Portability

`app/utils/paths.py` derives every path from the app root (or `TRANSCRIBER_HOME`). Settings, models,
output, logs, cache and the bundled `runtime/` all live under the folder — nothing is written elsewhere.

## i18n

`app/i18n` loads `locales/<code>.json` flat key→string maps. `t("key")` resolves the active locale,
falls back to English, then to the key. The locale is set once at startup from `config.ui_language`.
