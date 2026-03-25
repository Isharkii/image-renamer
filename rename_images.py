import os
import re
import shutil
import base64
from openai import OpenAI

# Load .env file if present
_env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_env_path):
    with open(_env_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())

IMAGES_DIR = os.path.join(os.path.dirname(__file__), "images")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "renamed images")
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def encode_image(path: str) -> tuple[str, str]:
    ext = os.path.splitext(path)[1].lower()
    media_type_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }
    with open(path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("utf-8")
    return data, media_type_map[ext]


def extract_title(client: OpenAI, image_path: str) -> str:
    data, media_type = encode_image(image_path)
    response = client.chat.completions.create(
        model="gpt-4o",
        max_tokens=256,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{media_type};base64,{data}",
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            "What is the main title or headline displayed in this image? "
                            "Reply with ONLY the title text, nothing else. "
                            "If there are multiple lines that form the title, join them with a space. "
                            "Do not include subtitles, captions, or body text."
                        ),
                    },
                ],
            }
        ],
    )
    return response.choices[0].message.content.strip()


def sanitize_filename(title: str, max_length: int = 100) -> str:
    # Remove characters not allowed in filenames
    sanitized = re.sub(r'[\\/*?:"<>|]', "", title)
    # Replace newlines/tabs with spaces
    sanitized = re.sub(r"[\n\r\t]+", " ", sanitized)
    # Collapse multiple spaces
    sanitized = re.sub(r" +", " ", sanitized).strip()
    return sanitized[:max_length]


def main():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "OPENAI_API_KEY environment variable is not set. "
            "Export it before running: export OPENAI_API_KEY=sk-..."
        )

    client = OpenAI(api_key=api_key)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    image_files = [
        f for f in os.listdir(IMAGES_DIR)
        if os.path.splitext(f)[1].lower() in SUPPORTED_EXTENSIONS
    ]

    if not image_files:
        print("No images found in the 'images' folder.")
        return

    print(f"Found {len(image_files)} image(s). Processing...\n")

    for filename in sorted(image_files):
        src_path = os.path.join(IMAGES_DIR, filename)
        ext = os.path.splitext(filename)[1].lower()

        print(f"  [{filename}]")
        try:
            title = extract_title(client, src_path)
            new_name = sanitize_filename(title) + ext

            # Avoid overwriting if two images produce the same title
            dst_path = os.path.join(OUTPUT_DIR, new_name)
            counter = 1
            while os.path.exists(dst_path):
                new_name = f"{sanitize_filename(title)} ({counter}){ext}"
                dst_path = os.path.join(OUTPUT_DIR, new_name)
                counter += 1

            shutil.move(src_path, dst_path)
            print(f"  -> '{new_name}'\n")
        except Exception as e:
            print(f"  ERROR: {e}\n")

    print("Done. Renamed images are in the 'renamed images' folder.")


if __name__ == "__main__":
    main()
