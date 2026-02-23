import io
import json
import os
import re
import subprocess
import tempfile

from PIL import Image

from app.config import MAX_TOKENS, MODEL_MAP
from app.models import ImageAnalysisResult

SYSTEM_PROMPT = """Return ONLY valid JSON. No markdown, no commentary.
{"image_width_px":<int>,"image_height_px":<int>,"shapes":[{"shape_type":"rectangle|rounded_rectangle|oval|right_arrow|left_arrow|up_arrow|down_arrow|line|text_box","x_px":<float>,"y_px":<float>,"width_px":<float>,"height_px":<float>,"fill_color":{"r":<int>,"g":<int>,"b":<int>} or null,"border":{"color":{"r":<int>,"g":<int>,"b":<int>},"width_pt":<float>} or null,"text":{"content":"<str>","font_size_pt":<float>,"font_color":{"r":<int>,"g":<int>,"b":<int>},"bold":<bool>,"alignment":"center"} or null,"rotation_degrees":0}]}
For lines: set end_x_px,end_y_px. Use null for no fill/border. Back-to-front order."""

CLAUDE_CODE_TIMEOUT = 600
MAX_DIMENSION = 384

_SYSTEM_PROMPT_FILE = "/tmp/_img2ppt_system_prompt.txt"
with open(_SYSTEM_PROMPT_FILE, "w") as _f:
    _f.write(SYSTEM_PROMPT)


def _clean_env():
    env = dict(os.environ)
    env.pop("CLAUDECODE", None)
    env.pop("CLAUDE_CODE_ENTRYPOINT", None)
    return env


def _resize_and_save(image_bytes: bytes) -> tuple[str, int, int, int, int]:
    """Resize image, save to temp file. Returns (path, orig_w, orig_h, resized_w, resized_h)."""
    img = Image.open(io.BytesIO(image_bytes))
    orig_w, orig_h = img.size

    # Resize
    img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)
    resized_w, resized_h = img.size

    # Convert RGBA to RGB for JPEG compatibility
    if img.mode == "RGBA":
        img = img.convert("RGB")

    tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
    img.save(tmp, format="JPEG", quality=60)
    tmp.close()

    return tmp.name, orig_w, orig_h, resized_w, resized_h


def analyze_image(image_bytes: bytes, media_type: str, model_key: str) -> ImageAnalysisResult:
    # Step 1: Resize and save to temp file
    tmp_path, orig_w, orig_h, resized_w, resized_h = _resize_and_save(image_bytes)

    try:
        # Step 2: Build prompt
        scale_x = orig_w / resized_w
        scale_y = orig_h / resized_h

        user_prompt = (
            f"Read {tmp_path}. "
            f"Original: {orig_w}x{orig_h}. "
            f"Scale coords by {scale_x:.2f}x, {scale_y:.2f}y. "
            f"Return ONLY the JSON with all shapes."
        )

        claude_bin = os.environ.get("CLAUDE_CODE_PATH", "claude")

        with open(_SYSTEM_PROMPT_FILE, "r") as f:
            sys_prompt = f.read()

        # Step 3: Call Claude CLI
        args = [
            claude_bin,
            "-p", "-",
            "--output-format", "json",
            "--model", MODEL_MAP[model_key],
            "--append-system-prompt", sys_prompt,
            "--tools", "Read",
            "--add-dir", "/tmp",
            "--no-session-persistence",
            "--dangerously-skip-permissions",
        ]

        result = subprocess.run(
            args,
            input=user_prompt,
            capture_output=True,
            text=True,
            timeout=CLAUDE_CODE_TIMEOUT,
            env=_clean_env(),
        )
    finally:
        os.unlink(tmp_path)

    if result.returncode != 0:
        raise RuntimeError(
            f"Claude CLI failed (exit {result.returncode}): "
            f"{result.stderr[:500]} | {result.stdout[:500]}"
        )

    raw_output = result.stdout.strip()
    if not raw_output:
        raise RuntimeError(f"Claude CLI returned empty output. stderr: {result.stderr[:500]}")

    # Parse CLI JSON wrapper
    try:
        cli_response = json.loads(raw_output)
        if isinstance(cli_response, dict) and "result" in cli_response:
            raw_text = cli_response["result"]
        else:
            raw_text = raw_output
    except json.JSONDecodeError:
        raw_text = raw_output

    # Extract JSON from response
    cleaned = raw_text.strip()
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL)
    if match:
        cleaned = match.group(1)

    json_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if json_match:
        cleaned = json_match.group(0)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Failed to parse JSON: {e}\nRaw: {raw_output[:500]}")

    analysis = ImageAnalysisResult(**data)
    analysis.image_width_px = orig_w
    analysis.image_height_px = orig_h

    return analysis
