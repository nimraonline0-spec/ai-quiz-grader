# AI Quiz Grader

AI Quiz Grader is a Python-based vision grading system designed for a **specific scanned quiz**. It uses a vision-language model to read the student's answers from quiz images, combines answers from multiple pages, and automatically calculates the final score.

The grader is designed specifically for this quiz and does not aim to be a general-purpose quiz grader.

---

## Features

* Reads scanned quiz pages using a vision-language model.
* Processes multiple quiz images.
* Extracts Part A MCQ answers.
* Extracts Part B ordering sequences.
* Extracts the handwritten Part C response.
* Combines answers from all four pages.
* Handles questions that are not present on a particular page.
* Uses a predefined gold key for this specific quiz.
* Calculates Part A, Part B, Part C, and overall scores.
* Validates input images before processing.
* Generates `results.json`.
* Generates structured `logs.jsonl`.
* Supports custom model, output, and log file arguments.

---

## Requirements

* **Python 3.14**
* Internet connection
* OpenAI-compatible API access
* A vision-language model supported by the configured API

Install the required packages:

```bash
python -m pip install -r requirements.txt
```

The `requirements.txt` file contains:

```text
openai
python-dotenv
Pillow
```

---

## Environment Setup

Create a `.env` file in the project directory.

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_BASE_URL=your_api_base_url_here
```

The program loads these values using `python-dotenv`.

**Do not share a real API key publicly.**

The model used by default is defined directly in the grader:

```text
qwen/qwen3-vl-32b-instruct
```

A different model can also be provided through the command line using `--model`.

---

## Project Structure

```text
FirstName_RollNumber_02/
│
├── quiz_pages/                       # Scanned quiz pages
│   ├── Page_1.jpg
│   ├── Page_2.jpg
│   ├── Page_3.jpg
│   └── Page_4.jpg
│
├── .env.example                     # Environment variable template
├── .env                             # Local API configuration
├── requirements.txt                 # Python dependencies
├── README.md                        # Project documentation
├── rollNumber_02_grader.py          # Main quiz grader
├── results.json                     # Generated grading result
└── logs.jsonl                       # Generated processing logs
```

`results.json` and `logs.jsonl` are generated automatically when the grader runs.

---

## How It Works

```text
Quiz Images
     |
     v
Image Validation
     |
     v
Image → Base64
     |
     v
Qwen Vision Model
     |
     v
Answer Extraction
     |
     v
Answer Parsing
     |
     v
Combine Answers
     |
     v
Automatic Grading
     |
     +--------> results.json
     |
     +--------> logs.jsonl
```

### 1. Image Validation

Before processing, the grader checks that:

* the image exists
* the image can be opened
* the image is a valid image file

### 2. Image Processing

Images are converted to RGB JPEG format and resized when necessary.

The image is then encoded as Base64 and sent to the vision-language model.

### 3. Vision Extraction

The model reads only the visible content of each quiz page.

It extracts:

* Part A answers
* B1 sequence
* B2 sequence
* Part C written response

If something is not visible on a page, the model returns `NOT_PRESENT`.

### 4. Parsing

The model response is parsed using Python regular expressions.

Part A answers are converted into `A`, `B`, `C`, or `D`.

Part B sequences are cleaned so that only letters `A-H` are retained.

### 5. Combining Pages

The answers from all four pages are combined into one result.

The current quiz layout places:

* Part A across the quiz pages
* B1 on Page 3
* B2 on Page 4
* Part C on Page 4

The grader also uses page position when necessary to correctly identify B1 and B2.

### 6. Grading

The extracted answers are compared against the predefined answer key.

---

## Quiz Structure

The grader is specifically designed for this quiz.

### Part A

Part A contains 8 multiple-choice questions.

**Maximum: 4 marks**

### Part B

Part B contains two ordering questions:

* B1
* B2

Each answer contains exactly 8 letters from `A-H`.

**Maximum: 4 marks**

### Part C

Part C contains a handwritten response.

The grader checks whether the response contains the required concepts expected for this specific question.

**Maximum: 2 marks**

### Total

**Maximum score: 10 marks**

---

## Gold Key

### Part A

```text
Q1 = C
Q2 = B
Q3 = A
Q4 = B
Q5 = A
Q6 = A
Q7 = C
Q8 = D
```

### Part B

```text
B1 = CEAGBDFH
B2 = DAHBGFEC
```

The gold key is built into the Python grader because this project is designed for this specific quiz.

---

## Part A Grading

Each student's answer is compared with the corresponding answer in the gold key.

There are 8 questions worth 4 marks in total.

```text
score = (correct answers / 8) × 4
```

For example, if the student gets 6 out of 8 correct:

```text
(6 / 8) × 4 = 3.0 marks
```

---

## Part B Grading

Each B1 and B2 sequence contains 8 positions.

Every position is compared with the corresponding position in the gold sequence.

The two sequence ratios are then averaged and converted to 4 marks.

```text
score = ((B1 ratio + B2 ratio) / 2) × 4
```

---

## Part C Grading

The Part C answer is checked for required concepts:

```text
role
input
step
json
```

The scoring is:

```text
3 or 4 concepts found → 2 marks
2 concepts found        → 1 mark
0 or 1 concept found    → 0 marks
```

If Part C is not present:

```text
0 marks
```

---

## Running the Grader

First, verify that the command-line interface works:

```bash
python rollNumber_02_grader.py --help
```

Then run the grader with all four quiz pages:

```bash
python rollNumber_02_grader.py --images quiz_pages\Page_1.jpg quiz_pages\Page_2.jpg quiz_pages\Page_3.jpg quiz_pages\Page_4.jpg
```

The grader will process the pages and generate:

```text
results.json
logs.jsonl
```

---

## Custom Output and Log Files

The output and log filenames can be changed using `--out` and `--logs`.

```bash
python rollNumber_02_grader.py --images quiz_pages\Page_1.jpg quiz_pages\Page_2.jpg quiz_pages\Page_3.jpg quiz_pages\Page_4.jpg --out results.json --logs logs.jsonl
```

---

## Using a Different Model

The default model is:

```text
qwen/qwen3-vl-32b-instruct
```

A different compatible model can be provided using `--model`.

Example:

```bash
python rollNumber_02_grader.py --images quiz_pages\Page_1.jpg quiz_pages\Page_2.jpg quiz_pages\Page_3.jpg quiz_pages\Page_4.jpg --model qwen/qwen3-vl-32b-instruct
```

---

## Temperature

The default temperature is `0.0`.

It can be changed using `--temperature`.

Example:

```bash
python rollNumber_02_grader.py --images quiz_pages\Page_1.jpg quiz_pages\Page_2.jpg quiz_pages\Page_3.jpg quiz_pages\Page_4.jpg --temperature 0
```

A temperature of `0` is used for more consistent extraction.

---

## Output

### results.json

`results.json` contains:

* Part A score
* Part B score
* Part C score
* Overall score
* Extracted student answers

Example:

```json
{
  "totals": {
    "part_a": {
      "score": 4.0,
      "max": 4.0,
      "raw_correct": 8,
      "raw_max": 8
    },
    "part_b": {
      "score": 4.0,
      "max": 4.0,
      "b1": 1.0,
      "b2": 1.0
    },
    "part_c": {
      "score": 2.0,
      "max": 2.0,
      "status": "GRADED"
    },
    "overall": {
      "score": 10.0,
      "max": 10.0
    }
  },
  "answers": {
    "part_a": {},
    "b1": null,
    "b2": null,
    "part_c": null
  }
}
```

The actual values depend on the student's scanned answers.

---

## logs.jsonl

`logs.jsonl` stores structured information about the grading process.

It can contain events such as:

```text
grade.start
vision.parse.start
vision.parse.clean
vision.parse.error
grade.part_a
grade.part_b
grade.part_c
grade.done
```

Each log entry contains:

* timestamp
* log level
* event name
* unique run ID (`cid`)
* relevant processing information

Errors during individual page processing are also recorded.

---

## Error Handling

The grader checks:

* whether image files exist
* whether images are valid
* whether the vision model successfully processes a page
* whether extracted answers follow the expected format

If one page fails during processing, the error is printed and recorded in `logs.jsonl`.

The remaining successfully processed pages can still be combined and graded.

---

## Technologies

* **Python 3.14**
* **OpenAI Python SDK**
* **Qwen3-VL-32B-Instruct**
* **Pillow**
* **python-dotenv**
* **JSON / JSONL**
* **Regular Expressions**
* **Base64 image encoding**

---

## Important Notes

This grader is intentionally designed for the specific quiz used in this assignment.

The following are quiz-specific:

* Part A gold answers
* B1 gold sequence
* B2 gold sequence
* Part C grading criteria
* Page-based B1/B2 identification
* Quiz structure

Therefore, the grader is **not intended to be a universal quiz grading system**.

Its purpose is to demonstrate that a vision-language model can read the scanned quiz and that normal Python logic can parse, combine, and grade the extracted answers reliably.

---

## Assignment Result

The system processes the four scanned quiz pages, extracts the student's answers using a vision-language model, combines the page-level results, and automatically calculates the final score.

**Maximum Score: 10 marks**
