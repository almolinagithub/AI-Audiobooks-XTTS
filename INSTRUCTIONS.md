# Instructions

## Quick Start

Clone repository:

```bash
git clone https://github.com/almolinagithub/AI-Audiobooks-XTTS.git
cd AI-Audiobooks-XTTS
```

Create virtual environment:

```bash
python3.10 -m venv xtts-env
source xtts-env/bin/activate
```

Upgrade pip:

```bash
pip install --upgrade pip
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

# Required Ollama Models

Recommended translation model:

```bash
ollama pull qwen3:14b
```

Optional coding model:

```bash
ollama pull qwen2.5-coder:14b
```

Verify models:

```bash
ollama list
```

Start Ollama if needed:

```bash
ollama serve
```

---

# Install Calibre

Install:

```bash
brew install calibre
```

Verify:

```bash
ebook-convert --version
```

---

# Convert EPUB to TXT

Example:

```bash
ebook-convert "Beyond the Aquila Rift.epub" "Beyond the Aquila Rift.txt"
```

---

# Add Speaker Voice

Place your voice sample inside:

```text
speakers/
```

Example:

```text
speakers/MyVoice.wav
```

Recommended format:

```text
- WAV format
- mono preferred
- clean voice
- no background noise
- 10–60 seconds
```

---

# Run the Pipeline

Launch:

```bash
python scripts/xtts_audiobook_with_translator.py
```

The script will ask for:

- translation language
- speaker voice
- XTTS chunk size
- voice speed

---

# Recommended Settings

## XTTS Chunk Size

Recommended:

```text
1200–1800
```

Avoid:

```text
250
```

because extremely small chunks create:
- robotic pacing
- excessive fragmentation
- slower generation

---

## Voice Speed

Recommended:

```text
1.0
```

Examples:

```text
0.9 = slower voice
1.1 = faster voice
```

---

# Workflow Overview

```text
EPUB
↓
TXT conversion
↓
Source chunk creation
↓
Ollama translation
↓
Merge and cleanup
↓
XTTS chunk creation
↓
WAV generation
```

---

# Output Structure

Generated files will appear inside:

```text
projects/PROJECT_NAME/
```

Typical folders:

```text
merged/
translated_chunks/
xtts_chunks/
wav_output/
```

---

# Verify Installation

Check installed versions:

```bash
pip show TTS torch transformers
```

Expected:

```text
TTS 0.22.0
torch 2.5.1
transformers 4.46.2
```

Verify transformers compatibility:

```bash
python -c "from transformers import BeamSearchScorer; print('OK')"
```

---

# Known Fixes

---

## BeamSearchScorer ImportError

Error:

```text
ImportError: cannot import name 'BeamSearchScorer'
```

Fix:

```bash
pip install "transformers==4.46.2" "tokenizers<0.21"
```

---

## PyTorch weights_only Error

Error:

```text
_pickle.UnpicklingError
```

Fix:

```bash
pip uninstall -y torch torchaudio torchvision
pip install "torch==2.5.1" "torchaudio==2.5.1"
```

---

## Ollama Not Running

Fix:

```bash
ollama serve
```

Verify:

```bash
ollama list
```

---

# Update Dependencies

Generate fresh requirements file:

```bash
pip freeze > requirements.txt
```

---

# GitHub Push

Initialize Git:

```bash
git init
git add .
git commit -m "Initial commit"
```

Add GitHub repository:

```bash
git remote add origin https://github.com/almolinagithub/AI-Audiobooks-XTTS.git
git branch -M main
git push -u origin main
```

---

# Recommended .gitignore

```gitignore
xtts-env/
__pycache__/
*.pyc

input/
projects/
merged/
translated_chunks/
xtts_chunks/
output/

*.wav
*.mp3
*.m4b
*.epub
*.txt

.DS_Store
```

---

# Useful Ollama Commands

List models:

```bash
ollama list
```

Run model:

```bash
ollama run qwen3:14b
```

Remove model:

```bash
ollama rm MODEL_NAME
```

Pull model:

```bash
ollama pull qwen3:14b
```

---

# Future Improvements

Possible upgrades:

- automatic MP3 merging
- chapter-aware TTS
- GUI interface
- multi-speaker support
- subtitle generation
- RAG translation memory
- Docker support
- voice emotion control
- automatic audiobook export

---

# Legal Notice

This project is intended for:
- research
- accessibility
- educational
- personal use

Please respect copyright laws when processing commercial books.
