from flask import Flask, request, jsonify, render_template
import anthropic
import base64
import os

app = Flask(__name__)
client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_BYTES = 10 * 1024 * 1024  # 10 MB

MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/scan", methods=["POST"])
def scan():
    if "image" not in request.files:
        return jsonify({"error": "No image uploaded."}), 400

    file = request.files["image"]
    column = request.form.get("column", "played")

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Unsupported file type. Use JPG, PNG, or WebP."}), 400

    image_bytes = file.read()
    if len(image_bytes) > MAX_BYTES:
        return jsonify({"error": "Image too large. Max 10 MB."}), 400

    image_data = base64.standard_b64encode(image_bytes).decode("utf-8")
    media_type = MEDIA_TYPES[ext]

    column_instruction = (
        "the PLAYED column (what the player registered for their deck)"
        if column == "played"
        else "the TOTAL column (all cards opened from boosters)"
    )

    prompt = f"""This is a Magic: The Gathering draft registration sheet. Players mark cards they opened from booster packs using Roman numerals or tally marks in two columns: TOTAL (all opened cards) and PLAYED (their registered deck list).

Please read {column_instruction} and output the card list in this exact format:
- One card per line
- Quantity as an Arabic numeral followed by a space, then the card name
- Only include cards with a quantity greater than zero
- Do not include any extra commentary, headers, or blank lines — just the list

Example output:
1 Arcane Omens
2 Impractical Joke
1 Monstrous Rage

If the handwriting is unclear for a specific card, make your best guess based on context (this is a Magic set). If a quantity is ambiguous, default to 1."""

    try:
        message = client.messages.create(
            model="claude-opus-4-8",
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": image_data,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        )
        return jsonify({"result": message.content[0].text.strip()})
    except anthropic.APIError as e:
        return jsonify({"error": f"API error: {str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=False)
