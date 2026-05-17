from pathlib import Path
from TTS.api import TTS
import subprocess
import shutil
import sys
import re
import time
import json
import urllib.request


BASE_DIR = Path(__file__).resolve().parent.parent
INPUTS_DIR = BASE_DIR / "inputs"
PROJECTS_DIR = BASE_DIR / "projects"
SPEAKERS_DIR = BASE_DIR / "speakers"

XTTS_MODEL = "tts_models/multilingual/multi-dataset/xtts_v2"

DEFAULT_TRANSLATION_CHUNK_WORDS = 1200
DEFAULT_XTTS_CHUNK_CHARS = 1800
AUDIO_BITRATE = "96k"


LANGUAGES = {
    "1": ("English", "en"),
    "2": ("Italian", "it"),
    "3": ("Spanish", "es"),
    "4": ("French", "fr"),
    "5": ("German", "de"),
    "6": ("Portuguese", "pt"),
    "7": ("Russian", "ru"),
    "8": ("Japanese", "ja"),
    "9": ("Chinese", "zh-cn"),
}


OLLAMA_MODELS = {
    "1": "qwen3:14b",
    "2": "qwen2.5:7b-instruct",
    "3": "qwen2.5-coder:14b",
    "4": "custom",
}


def format_time(seconds):
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


class Timer:
    def __init__(self, label):
        self.label = label

    def __enter__(self):
        self.start = time.time()
        print(f"\n▶ Starting: {self.label}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed = time.time() - self.start
        print(f"✓ Finished: {self.label} in {format_time(elapsed)}")


def ask(label, default=None):
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or default


def yes_no(label, default="y"):
    while True:
        value = ask(label + " (y/n)", default).lower()
        if value in ["y", "yes"]:
            return True
        if value in ["n", "no"]:
            return False
        print("Please answer yes or no.")


def safe_name(name):
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_")


def natural_key(path):
    nums = re.findall(r"\d+", path.name)
    return int(nums[-1]) if nums else 999999


def clean_text(text):
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
    text = text.replace("\r", "")

    text = re.sub(
        r"(?is)^.*?(?:\.\.\.\s*done thinking\.|done thinking\.|</think>)",
        "",
        text,
    )

    junk_patterns = [
        r"^Thinking\.\.\.\s*",
        r"^\.\.\.done thinking\.\s*",
        r"^Here is the .*?translation:?\s*",
        r"^Here is the translation:?\s*",
        r"^Ecco la traduzione.*?:?\s*",
        r"^Translation:?\s*",
        r"^Traduzione:?\s*",
        r"^Certamente[:,]?\s*",
        r"^Sure[:,]?\s*",
        r"^Of course[:,]?\s*",
    ]

    for pattern in junk_patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE | re.MULTILINE)

    text = re.sub(
        r"\b(\w{1,12})\n\1(\w+)",
        r"\1\2",
        text,
        flags=re.UNICODE,
    )

    text = re.sub(r"(?<!\n)\n(?!\n)(?=[a-zà-öø-ÿ])", " ", text)

    text = text.replace("“", '"').replace("”", '"')
    text = text.replace("‘", "'").replace("’", "'")

    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)

    return text.strip()


def choose_from_menu(title, options, default="1"):
    print(f"\n{title}")
    for key, value in options.items():
        if isinstance(value, tuple):
            print(f"{key}. {value[0]} ({value[1]})")
        else:
            print(f"{key}. {value}")

    while True:
        choice = ask("Choose option", default)
        if choice in options:
            return options[choice]
        print("Invalid option.")


def choose_input_file():
    INPUTS_DIR.mkdir(exist_ok=True)
    files = sorted(INPUTS_DIR.glob("*.txt"))

    if not files:
        sys.exit(f"No .txt files found in: {INPUTS_DIR}")

    print("\nAvailable input files:")
    for i, file in enumerate(files, 1):
        print(f"{i}. {file.name}")

    while True:
        try:
            choice = int(ask("Choose file", "1"))
        except ValueError:
            print("Please enter a valid number.")
            continue

        if 1 <= choice <= len(files):
            selected = files[choice - 1]
            if yes_no(f"Confirm input file: {selected.name}?", "y"):
                return selected

        print("Invalid selection.")


def choose_language(title, default="1"):
    lang_name, lang_code = choose_from_menu(title, LANGUAGES, default)
    if yes_no(f"Confirm language: {lang_name}?", "y"):
        return lang_name, lang_code
    return choose_language(title, default)


def choose_model():
    model = choose_from_menu("Ollama model menu", OLLAMA_MODELS, "2")
    if model == "custom":
        model = ask("Enter custom Ollama model", "qwen2.5:7b-instruct")

    if yes_no(f"Confirm model: {model}?", "y"):
        return model

    return choose_model()


def build_translation_prompt(src_lang, dst_lang, text):
    return f"""
/no_think

Translate from {src_lang} to {dst_lang}.
Return ONLY the translated text.
Do not explain.
Do not summarize.
Preserve literary style, tone, rhythm, dialogue and atmosphere.

TEXT:
{text}
""".strip()


def ollama_generate(model, prompt, retries=3):
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
            "num_ctx": 8192,
            "num_predict": 2500,
        },
    }

    data = json.dumps(payload).encode("utf-8")

    for attempt in range(1, retries + 1):
        try:
            start = time.time()
            print(f"Sending prompt to Ollama... attempt {attempt}/{retries}")

            request = urllib.request.Request(
                "http://localhost:11434/api/generate",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            with urllib.request.urlopen(request, timeout=900) as response:
                result = json.loads(response.read().decode("utf-8"))

            elapsed = time.time() - start
            print(f"Ollama response received in {format_time(elapsed)}")

            return result.get("response", "").strip()

        except Exception as e:
            print(f"Ollama error on attempt {attempt}/{retries}: {e}")
            if attempt < retries:
                time.sleep(5)

    raise RuntimeError("Ollama generation failed after retries.")


def choose_speaker_file():
    SPEAKERS_DIR.mkdir(exist_ok=True)
    speaker_files = sorted(SPEAKERS_DIR.glob("*.wav"))

    if speaker_files:
        print("\nAvailable speaker samples:")
        for i, file in enumerate(speaker_files, 1):
            print(f"{i}. {file.name}")

        print("0. Enter custom path")

        choice = ask("Choose speaker sample", "1")

        if choice != "0":
            selected = speaker_files[int(choice) - 1]
            if yes_no(f"Confirm speaker sample: {selected.name}?", "y"):
                return selected

    custom = Path(ask("Enter speaker WAV path"))
    if not custom.exists():
        sys.exit(f"Speaker file not found: {custom}")

    return custom


def estimate_words(input_file):
    text = input_file.read_text(encoding="utf-8", errors="ignore")
    return len(text.split())


def split_for_translation(input_file, project_dir, chunk_words):
    chunks_dir = project_dir / "source_chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)

    existing = sorted(chunks_dir.glob("chunk_*.txt"), key=natural_key)
    if existing:
        print(f"\nExisting source chunks found: {len(existing)}")
        if yes_no("Skip source chunk creation?", "y"):
            return chunks_dir

        if yes_no("Delete existing source chunks and recreate?", "n"):
            for file in existing:
                file.unlink()
        else:
            return chunks_dir

    text = input_file.read_text(encoding="utf-8", errors="ignore")
    words = text.split()

    estimated = (len(words) + chunk_words - 1) // chunk_words
    print(f"\nWords: {len(words)}")
    print(f"Estimated translation chunks: {estimated}")

    if not yes_no("Proceed with source chunk creation?", "y"):
        sys.exit("Cancelled.")

    count = 0
    for i in range(0, len(words), chunk_words):
        chunk_words_list = words[i:i + chunk_words]
        if len(chunk_words_list) < 5:
            continue

        count += 1
        out = chunks_dir / f"chunk_{count:05d}.txt"
        out.write_text(" ".join(chunk_words_list), encoding="utf-8")

    print(f"Source chunks created: {count}")
    return chunks_dir


def translate_chunks(chunks_dir, project_dir, src_lang, dst_lang, model):
    raw_dir = project_dir / "translated_raw"
    clean_dir = project_dir / "translated_clean"
    raw_dir.mkdir(parents=True, exist_ok=True)
    clean_dir.mkdir(parents=True, exist_ok=True)

    chunks = sorted(chunks_dir.glob("chunk_*.txt"), key=natural_key)
    total = len(chunks)

    start = time.time()

    for index, chunk in enumerate(chunks, 1):
        raw_out = raw_dir / chunk.name
        clean_out = clean_dir / chunk.name

        if clean_out.exists() and clean_out.stat().st_size > 0:
            print(f"[{index}/{total}] Skipping already translated: {chunk.name}")
            continue

        elapsed = time.time() - start
        avg = elapsed / max(index, 1)
        remaining = avg * (total - index + 1)

        print(f"\n[{index}/{total}] Translating: {chunk.name}")
        print(f"Elapsed: {format_time(elapsed)} | Estimated remaining: {format_time(remaining)}")

        text = chunk.read_text(encoding="utf-8", errors="ignore")
        prompt = build_translation_prompt(src_lang, dst_lang, text)

        raw_text = ollama_generate(model, prompt)
        clean = clean_text(raw_text)

        raw_out.write_text(raw_text, encoding="utf-8")
        clean_out.write_text(clean, encoding="utf-8")

    return clean_dir


def merge_text(source_dir, project_dir, output_name):
    merged_dir = project_dir / "merged"
    merged_dir.mkdir(parents=True, exist_ok=True)

    output_file = merged_dir / output_name
    files = sorted(source_dir.glob("*.txt"), key=natural_key)

    with output_file.open("w", encoding="utf-8") as out:
        for file in files:
            text = clean_text(file.read_text(encoding="utf-8", errors="ignore"))
            if text:
                out.write(text)
                out.write("\n\n")

    print(f"\nMerged text created: {output_file}")
    return output_file


def split_text_smart(text, max_chars):
    paragraphs = re.split(r"\n\s*\n", text)
    chunks = []
    current = ""

    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue

        if len(paragraph) > max_chars:
            sentences = re.split(r"(?<=[.!?;:])\s+", paragraph)
            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence:
                    continue

                if len(current) + len(sentence) + 1 <= max_chars:
                    current += (" " if current else "") + sentence
                else:
                    if current:
                        chunks.append(current.strip())
                    current = sentence
        else:
            if len(current) + len(paragraph) + 2 <= max_chars:
                current += ("\n\n" if current else "") + paragraph
            else:
                if current:
                    chunks.append(current.strip())
                current = paragraph

    if current.strip():
        chunks.append(current.strip())

    return chunks


def split_for_xtts(text_file, project_dir, chunk_chars):
    xtts_chunks_dir = project_dir / "xtts_chunks"
    xtts_chunks_dir.mkdir(parents=True, exist_ok=True)

    existing = sorted(xtts_chunks_dir.glob("chunk_*.txt"), key=natural_key)
    if existing:
        print(f"\nExisting XTTS chunks found: {len(existing)}")
        if yes_no("Skip XTTS chunk creation?", "y"):
            return xtts_chunks_dir

        if yes_no("Delete existing XTTS chunks and recreate?", "n"):
            for file in existing:
                file.unlink()
        else:
            return xtts_chunks_dir

    text = clean_text(text_file.read_text(encoding="utf-8", errors="ignore"))
    chunks = split_text_smart(text, chunk_chars)

    print(f"\nEstimated XTTS chunks: {len(chunks)}")

    if not yes_no("Proceed with XTTS chunk creation?", "y"):
        sys.exit("Cancelled.")

    for i, chunk in enumerate(chunks, 1):
        out = xtts_chunks_dir / f"chunk_{i:05d}.txt"
        out.write_text(chunk, encoding="utf-8")

    print(f"XTTS chunks created: {len(chunks)}")
    return xtts_chunks_dir


def generate_wav_xtts(xtts_chunks_dir, project_dir, speaker_wav, language_code, speed):
    wav_dir = project_dir / "wav"
    wav_dir.mkdir(parents=True, exist_ok=True)

    chunks = sorted(xtts_chunks_dir.glob("chunk_*.txt"), key=natural_key)
    total = len(chunks)

    existing = sorted(wav_dir.glob("part_*.wav"), key=natural_key)
    if existing:
        print(f"\nExisting WAV files found: {len(existing)}")
        if yes_no("Resume and skip existing WAV files?", "y"):
            pass
        elif yes_no("Delete existing WAV files and regenerate?", "n"):
            for wav in existing:
                wav.unlink()
        else:
            return wav_dir

    print("\nLoading XTTS model...")
    tts = TTS(XTTS_MODEL)
    print("XTTS model loaded.")

    start = time.time()
    generated = 0

    for index, chunk_file in enumerate(chunks, 1):
        out_file = wav_dir / f"part_{index:05d}.wav"

        if out_file.exists() and out_file.stat().st_size > 0:
            print(f"[{index}/{total}] Skipping existing: {out_file.name}")
            continue

        elapsed = time.time() - start
        avg = elapsed / max(index, 1)
        remaining = avg * (total - index + 1)

        print(f"\n[{index}/{total}] Generating WAV: {out_file.name}")
        print(f"Elapsed: {format_time(elapsed)} | Estimated remaining: {format_time(remaining)}")

        text = clean_text(chunk_file.read_text(encoding="utf-8", errors="ignore")).strip()

        if len(text) < 3:
            print(f"Skipping empty or too-short chunk: {chunk_file.name}")
            continue

        try:
            tts.tts_to_file(
                text=text,
                speaker_wav=str(speaker_wav),
                language=language_code,
                file_path=str(out_file),
                speed=speed,
            )
            generated += 1

        except Exception as e:
            print(f"\nERROR on {chunk_file.name}: {e}")
            with (project_dir / "xtts_errors.log").open("a", encoding="utf-8") as log:
                log.write(f"{chunk_file.name}: {e}\n")

            if not yes_no("Continue with next chunk?", "y"):
                raise

    print(f"\nGenerated new WAV files: {generated}")
    return wav_dir


def build_m4b(wav_dir, project_dir, title):
    if not shutil.which("ffmpeg"):
        sys.exit("FFmpeg not found. Install with: brew install ffmpeg")

    final_dir = project_dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)

    files_txt = wav_dir / "files.txt"
    merged_wav = wav_dir / "merged.wav"
    final_m4b = final_dir / f"{safe_name(title)}.m4b"

    wav_files = sorted(wav_dir.glob("part_*.wav"), key=natural_key)

    if not wav_files:
        sys.exit("No WAV files found.")

    print(f"\nWAV files to merge: {len(wav_files)}")

    if not yes_no("Proceed with WAV merge and M4B conversion?", "y"):
        print("Build cancelled.")
        return None

    with files_txt.open("w", encoding="utf-8") as f:
        for wav in wav_files:
            f.write(f"file '{wav.name}'\n")

    with Timer("WAV merge"):
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", "files.txt",
                "-c", "copy",
                "merged.wav",
            ],
            cwd=wav_dir,
            check=True,
        )

    with Timer("M4B conversion"):
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i", str(merged_wav),
                "-c:a", "aac",
                "-b:a", AUDIO_BITRATE,
                str(final_m4b),
            ],
            check=True,
        )

    print(f"\nFinal audiobook created: {final_m4b}")

    if yes_no("Delete temporary merged.wav to save disk space?", "y"):
        merged_wav.unlink(missing_ok=True)

    return final_m4b


def main():
    global_start = time.time()

    print("\n=== XTTS FULL AUDIOBOOK PIPELINE ===")
    print("Includes: optional Ollama translation → cleanup → XTTS voice cloning → M4B")

    input_file = choose_input_file()
    book_name = safe_name(input_file.stem)

    project_dir = PROJECTS_DIR / book_name
    project_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nProject directory: {project_dir}")

    word_count = estimate_words(input_file)
    print(f"Input word count estimate: {word_count}")

    do_translate = yes_no("Do you want to translate the text with Ollama?", "y")

    if do_translate:
        src_lang, _ = choose_language("Source language menu", "1")
        dst_lang, dst_code = choose_language("Target language menu", "2")
        model = choose_model()

        translation_chunk_words = int(
            ask("Words per translation chunk", str(DEFAULT_TRANSLATION_CHUNK_WORDS))
        )

        with Timer("Source chunk creation"):
            source_chunks = split_for_translation(
                input_file=input_file,
                project_dir=project_dir,
                chunk_words=translation_chunk_words,
            )

        if not yes_no(f"Confirm translation: {src_lang} → {dst_lang} using {model}?", "y"):
            sys.exit("Cancelled.")

        with Timer("Ollama translation"):
            text_source_dir = translate_chunks(
                chunks_dir=source_chunks,
                project_dir=project_dir,
                src_lang=src_lang,
                dst_lang=dst_lang,
                model=model,
            )

        merged_name = f"{book_name}_{dst_lang.lower()}.txt"
        xtts_language_code = dst_code

    else:
        merged_name = f"{book_name}_original.txt"
        _, xtts_language_code = choose_language("Text/audio language menu", "2")

        original_dir = project_dir / "original_clean"
        original_dir.mkdir(parents=True, exist_ok=True)

        original_file = original_dir / "chunk_00001.txt"
        original_file.write_text(
            clean_text(input_file.read_text(encoding="utf-8", errors="ignore")),
            encoding="utf-8",
        )

        text_source_dir = original_dir

    with Timer("Text merge and cleanup"):
        merged_file = merge_text(text_source_dir, project_dir, merged_name)

    xtts_chunk_chars = int(
        ask("Max characters per XTTS chunk", str(DEFAULT_XTTS_CHUNK_CHARS))
    )

    with Timer("XTTS chunk creation"):
        xtts_chunks = split_for_xtts(
            text_file=merged_file,
            project_dir=project_dir,
            chunk_chars=xtts_chunk_chars,
        )

    speaker_wav = choose_speaker_file()
    speed = float(ask("Voice speed", "1.0"))

    print("\nSummary:")
    print(f"- Input file: {input_file.name}")
    print(f"- Project: {project_dir}")
    print(f"- Translation: {'yes' if do_translate else 'no'}")
    print(f"- XTTS language code: {xtts_language_code}")
    print(f"- Speaker sample: {speaker_wav}")
    print(f"- Speed: {speed}")

    if not yes_no("Proceed with XTTS generation?", "y"):
        sys.exit("Cancelled.")

    with Timer("XTTS WAV generation"):
        wav_dir = generate_wav_xtts(
            xtts_chunks_dir=xtts_chunks,
            project_dir=project_dir,
            speaker_wav=speaker_wav,
            language_code=xtts_language_code,
            speed=speed,
        )

    title = ask("Final audiobook title", book_name)

    with Timer("Audiobook build"):
        final_file = build_m4b(wav_dir, project_dir, title)

    total_elapsed = time.time() - global_start

    print("\n=== PIPELINE COMPLETED ===")
    print(f"Total elapsed time: {format_time(total_elapsed)}")

    if final_file:
        print(f"Final file: {final_file}")


if __name__ == "__main__":
    main()