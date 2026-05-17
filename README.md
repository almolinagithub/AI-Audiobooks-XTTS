# AI-Audiobooks-XTTS
## Local AI Audiobook Translation + XTTS Pipeline

A fully local workflow for:

- Converting EPUB books to TXT
- Translating books with local LLMs via Ollama
- Chunking text automatically
- Generating audiobooks with XTTS v2
- Using custom cloned voices
- Running entirely offline on macOS (Apple Silicon supported)

---

# Features

- Local translation using Ollama models
- XTTS v2 multilingual voice cloning
- Automatic chapter/chunk splitting
- Custom speaker WAV support
- Automatic WAV generation
- Merge-ready audiobook pipeline
- Apple Silicon compatible (M1/M2/M3)
- Fully offline workflow

---

# Recommended Hardware

Minimum:
- Apple Silicon Mac
- 16 GB RAM

Recommended:
- M1 Pro / M2 Pro / M3 Pro
- 32 GB RAM+

Large books and large LLMs benefit significantly from additional RAM.

---

# Recommended Models

## Translation / General Usage

Recommended:

```bash
ollama pull qwen3:14b