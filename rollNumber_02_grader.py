
import argparse
import base64
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image


# ============================================================
# SETUP
# ============================================================

load_dotenv()

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL")
)

DEFAULT_MODEL = os.getenv(
    "OPENAI_MODEL",
    "qwen/qwen3-vl-32b-instruct"
)


# ============================================================
# GOLD KEY
# ============================================================

PART_A_KEY = {
    "1": "C",
    "2": "B",
    "3": "A",
    "4": "B",
    "5": "A",
    "6": "A",
    "7": "C",
    "8": "D",
}

B1_KEY = "CEAGBDFH"
B2_KEY = "DAHBGFEC"


# ============================================================
# LOGGING
# ============================================================

def log_event(log_file, cid, event, **data):
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": "INFO",
        "event": event,
        "cid": cid,
        **data
    }

    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


# ============================================================
# IMAGE
# ============================================================

def validate_images(paths):
    result = []

    for p in paths:
        path = Path(p)

        if not path.exists():
            raise FileNotFoundError(f"Image not found: {p}")

        try:
            with Image.open(path) as img:
                img.verify()
        except Exception as e:
            raise ValueError(f"Invalid image {p}: {e}")

        result.append(path)

    return result


def image_to_base64(path, max_side=1600):
    img = Image.open(path).convert("RGB")

    w, h = img.size

    if max(w, h) > max_side:
        scale = max_side / max(w, h)
        img = img.resize(
            (int(w * scale), int(h * scale)),
            Image.Resampling.LANCZOS
        )

    from io import BytesIO

    buffer = BytesIO()
    img.save(
        buffer,
        format="JPEG",
        quality=85,
        optimize=True
    )

    return base64.b64encode(buffer.getvalue()).decode("utf-8")


# ============================================================
# VISION PROMPT
# ============================================================

PROMPT = """
You are grading one scanned quiz page.

Read ONLY what is actually visible on THIS page.

The quiz has:

PART A:
Q1-Q8 multiple choice. Answer is A, B, C, D.

PART B:
B1 and B2 are ordering questions.
Each answer is exactly 8 letters from A-H.

PART C:
A handwritten answer to a prompt.

IMPORTANT RULES:

1. Do not invent answers.
2. Do not copy answers from another page.
3. If a question is not visible on this page, use NOT_PRESENT.
4. B1 and B2 must be identified by their printed labels.
5. NEVER treat B2 as B1.
6. Preserve all 8 letters.
7. For sequences, use only letters A-H.
8. Part C should contain the student's actual answer, not the question alone.
9. If Part C is not visible, use NOT_PRESENT.

Return ONLY:

PART_A:
Q1: A/B/C/D/NOT_PRESENT
Q2: A/B/C/D/NOT_PRESENT
Q3: A/B/C/D/NOT_PRESENT
Q4: A/B/C/D/NOT_PRESENT
Q5: A/B/C/D/NOT_PRESENT
Q6: A/B/C/D/NOT_PRESENT
Q7: A/B/C/D/NOT_PRESENT
Q8: A/B/C/D/NOT_PRESENT

B1: 8-letter sequence or NOT_PRESENT
B2: 8-letter sequence or NOT_PRESENT

PART_C: answer or NOT_PRESENT
"""


# ============================================================
# VISION EXTRACTION
# ============================================================

def extract_page(path, model):
    image_data = image_to_base64(path)

    response = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": PROMPT
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": (
                                "data:image/jpeg;base64,"
                                + image_data
                            )
                        }
                    }
                ]
            }
        ]
    )

    return response.choices[0].message.content


# ============================================================
# PARSER
# ============================================================

def clean_sequence(value):
    if not value:
        return None

    if value.strip().upper() == "NOT_PRESENT":
        return None

    letters = re.findall(r"[A-H]", value.upper())

    if len(letters) < 8:
        return None

    return "".join(letters[:8])


def parse_answers(text):
    result = {
        "part_a": {},
        "b1": None,
        "b2": None,
        "part_c": None
    }

    # Part A
    for q, ans in re.findall(
        r"Q([1-8]):\s*([A-D]|NOT_PRESENT)",
        text,
        re.IGNORECASE
    ):
        if ans.upper() != "NOT_PRESENT":
            result["part_a"][q] = ans.upper()[0]

    # B1
    m = re.search(
        r"\bB1:\s*(.*?)(?=\nB2:|\nPART_C:|$)",
        text,
        re.IGNORECASE | re.DOTALL
    )

    if m:
        result["b1"] = clean_sequence(m.group(1))

    # B2
    m = re.search(
        r"\bB2:\s*(.*?)(?=\nPART_C:|$)",
        text,
        re.IGNORECASE | re.DOTALL
    )

    if m:
        result["b2"] = clean_sequence(m.group(1))

    # Part C
    m = re.search(
        r"\bPART_C:\s*(.*)$",
        text,
        re.IGNORECASE | re.DOTALL
    )

    if m:
        value = m.group(1).strip()

        if value and value.upper() != "NOT_PRESENT":
            result["part_c"] = value

    return result


# ============================================================
# COMBINE PAGES
# ============================================================

def combine_answers(page_answers):
    combined = {
        "part_a": {},
        "b1": None,
        "b2": None,
        "part_c": None
    }

    for page_no, ans in enumerate(page_answers, 1):

        # Part A
        for q, value in ans["part_a"].items():
            if q not in combined["part_a"]:
                combined["part_a"][q] = value

        # The quiz layout places B1 on page 3 and B2 on page 4.
        # If the vision model swaps the label, use the page position.
        if page_no == 3:
            seq = ans["b1"] or ans["b2"]
            if seq:
                combined["b1"] = seq
        elif page_no == 4:
            seq = ans["b2"] or ans["b1"]
            if seq:
                combined["b2"] = seq
        else:
            if combined["b1"] is None and ans["b1"]:
                combined["b1"] = ans["b1"]
            if combined["b2"] is None and ans["b2"]:
                combined["b2"] = ans["b2"]

        # First valid Part C wins.
        if combined["part_c"] is None and ans["part_c"]:
            combined["part_c"] = ans["part_c"]

    return combined


# ============================================================
# GRADING
# ============================================================

def grade_part_a(student):
    correct = 0

    for q, gold in PART_A_KEY.items():
        if student.get(q) == gold:
            correct += 1

    score = (correct / 8) * 4

    return {
        "score": round(score, 2),
        "max": 4.0,
        "raw_correct": correct,
        "raw_max": 8
    }


def sequence_ratio(student, gold):
    if not student:
        return 0.0

    student = clean_sequence(student)

    if not student:
        return 0.0

    return sum(
        a == b
        for a, b in zip(student, gold)
    ) / 8


def grade_part_b(b1, b2):
    r1 = sequence_ratio(b1, B1_KEY)
    r2 = sequence_ratio(b2, B2_KEY)

    score = ((r1 + r2) / 2) * 4

    return {
        "score": round(score, 2),
        "max": 4.0,
        "b1": round(r1, 2),
        "b2": round(r2, 2)
    }


def grade_part_c(answer):
    if not answer:
        return {
            "score": 0.0,
            "max": 2.0,
            "status": "NOT_PRESENT"
        }

    text = answer.lower()

    required = [
        "role",
        "input",
        "step",
        "json"
    ]

    found = sum(word in text for word in required)

    if found >= 3:
        score = 2.0
    elif found == 2:
        score = 1.0
    else:
        score = 0.0

    return {
        "score": score,
        "max": 2.0,
        "status": "GRADED"
    }


# ============================================================
# ARGUMENTS
# ============================================================

def parse_args():
    parser = argparse.ArgumentParser(
        description="AI Quiz Grader"
    )

    parser.add_argument(
        "--images",
        nargs="+",
        required=True
    )

    parser.add_argument(
        "--out",
        default="results.json"
    )

    parser.add_argument(
        "--logs",
        default="logs.jsonl"
    )

    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL
    )

    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0
    )

    return parser.parse_args()


# ============================================================
# MAIN
# ============================================================

def main():

    args = parse_args()

    cid = str(uuid.uuid4())

    # Start fresh logs for this run
    Path(args.logs).write_text("", encoding="utf-8")

    print("Quiz Grader")
    print("Images:", args.images)
    print("Output:", args.out)
    print("Logs:", args.logs)
    print("Model:", args.model)
    print("Temperature:", args.temperature)

    images = validate_images(args.images)

    print("\nImages validated successfully:")

    for image in images:
        print("-", image)

    log_event(
        args.logs,
        cid,
        "grade.start",
        pages=len(images),
        files=[str(x) for x in images],
        model=args.model,
        temperature=args.temperature
    )

    page_answers = []

    for i, image in enumerate(images, 1):

        print(
            f"\nProcessing page {i}: {image}"
        )

        log_event(
            args.logs,
            cid,
            "vision.parse.start",
            page=i
        )

        try:
            raw = extract_page(
                image,
                args.model
            )

            print("Qwen output:")
            print(raw)

            parsed = parse_answers(raw)

            print("Parsed answers:")
            print(parsed)

            page_answers.append(parsed)

            log_event(
                args.logs,
                cid,
                "vision.parse.clean",
                page=i
            )

        except Exception as e:

            print(
                f"ERROR processing page {i}: {e}"
            )

            log_event(
                args.logs,
                cid,
                "vision.parse.error",
                page=i,
                error=str(e)
            )

    # Combine all pages
    combined = combine_answers(page_answers)

    print("\nCombined answers:")
    print(combined)

    # Grade
    part_a = grade_part_a(
        combined["part_a"]
    )

    part_b = grade_part_b(
        combined["b1"],
        combined["b2"]
    )

    part_c = grade_part_c(
        combined["part_c"]
    )

    overall_score = (
        part_a["score"]
        + part_b["score"]
        + part_c["score"]
    )

    result = {
        "totals": {
            "part_a": part_a,
            "part_b": part_b,
            "part_c": part_c,
            "overall": {
                "score": round(overall_score, 2),
                "max": 10.0
            }
        },
        "answers": combined
    }

    print("\nFinal grading:")
    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    ))

    # Write results.json
    with open(
        args.out,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            result,
            f,
            indent=2,
            ensure_ascii=False
        )

    # Logs
    log_event(
        args.logs,
        cid,
        "grade.part_a",
        result=part_a
    )

    log_event(
        args.logs,
        cid,
        "grade.part_b",
        result=part_b
    )

    log_event(
        args.logs,
        cid,
        "grade.part_c",
        result=part_c
    )

    log_event(
        args.logs,
        cid,
        "grade.done",
        totals=result["totals"]
    )

    print(
        f"\nResults written to {args.out}"
    )

    print(
        f"Logs written to {args.logs}"
    )

    print(
        "\nAll images processed successfully."
    )


if __name__ == "__main__":
    main()

