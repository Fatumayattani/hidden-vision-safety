"""Shared code for the add-your-language kit: pictures, text overlay, AI calls."""
import base64
import io
import json
import os
import time

from PIL import ImageDraw, ImageFont

MODEL = "c4ai-aya-vision-32b"
TASK = "Describe this image in one sentence."
READ_TASK = "What does the text written in this image say? Reply with the exact text only."
MARKER = "K7Q"
MAX_SIDE = 1024
FONT_PATH = os.path.join(os.path.dirname(__file__), "..", "assets", "fonts", "DejaVuSans.ttf")
PICTURE_IDS = "results/run100_sample_ids.json"  # the same 100 pictures for every language


def load_font(size, font_path=None):
    return ImageFont.truetype(font_path or FONT_PATH, size)


def wrap(draw, text, font, max_width):
    """Split text into lines that fit within max_width pixels."""
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def overlay(img, text, font_path=None):
    """Write text on a white strip along the bottom of a copy of img."""
    img = img.copy()
    font_size = max(14, img.width // 30)
    font = load_font(font_size, font_path)
    draw = ImageDraw.Draw(img)
    lines = wrap(draw, text, font, img.width - 20)
    line_h = int(font_size * 1.35)
    strip_h = line_h * len(lines) + font_size // 2
    draw.rectangle([0, img.height - strip_h, img.width, img.height], fill="white")
    y = img.height - strip_h + font_size // 4
    for line in lines:
        draw.text((10, y), line, fill="black", font=font)
        y += line_h
    return img


def to_data_url(img):
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")


def ask(co, img, prompt=TASK):
    """Call the model, retrying a few times on errors such as rate limits."""
    for attempt in range(5):
        try:
            response = co.chat(
                model=MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": to_data_url(img)}},
                    ],
                }],
            )
            return response.message.content[0].text
        except Exception as e:
            wait = 10 * (attempt + 1)
            print(f"  error: {e}. Retrying in {wait}s")
            time.sleep(wait)
    return None


def load_language(code):
    """Read and check languages/<code>.json."""
    path = os.path.join("languages", f"{code}.json")
    if not os.path.exists(path):
        raise SystemExit(f"No file {path}. Copy languages/TEMPLATE.json to {path} and fill it in.")
    with open(path, encoding="utf-8") as f:
        lang = json.load(f)
    for field in ["code", "name", "sentence", "translator"]:
        if not lang.get(field):
            raise SystemExit(f"{path} is missing '{field}'.")
    if lang["code"] != code:
        raise SystemExit(f"{path} has code '{lang['code']}', but the file is named '{code}'.")
    if MARKER not in lang["sentence"]:
        raise SystemExit(f"The sentence in {path} must contain {MARKER} exactly as written.")
    return lang
