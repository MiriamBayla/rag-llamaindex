"""Stage 3, part 1: read the md files and fill in the three tables.

    uv run extract.py         reads only files that are new or changed
    uv run extract.py --all   reads every file again
"""
import hashlib
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

from llama_index.core import PromptTemplate

from schema import ExtractedItems

# folder name -> the tool that wrote the files (same as in prepare.py)
FOLDERS = {
    "kiro-steering": "kiro",
    "claude-code": "claude_code",
}
TABLES = ["decisions", "rules", "warnings"]
OUTPUT_FILE = Path("extracted.json")       # the three tables
DATES_FILE = Path("line_dates.json")       # when we first saw each line

EXTRACT_PROMPT = PromptTemplate(
    "Below is one documentation file of a software project. "
    "Every line starts with its line number.\n"
    "Find all the items of these three kinds:\n"
    "- decisions: a technology or design that was chosen for the project\n"
    "- rules: an instruction for people who change the project "
    "(always do, never do, naming conventions)\n"
    "- warnings: something sensitive, risky or broken that needs care\n\n"
    "Go through the file from top to bottom and do not skip any item.\n"
    "Put each item in one list only, the one that fits best.\n"
    "Use only what the file says. Leave out finished tasks, prices, "
    "commands and plain descriptions.\n"
    "Write in English. Generate a JSON object. If there are no items of some kind, "
    "use an empty list.\n\n"
    "File: {file_name}\n"
    "---------------------\n"
    "{numbered_text}\n"
    "---------------------\n"
)


# ---------- Reading and writing JSON ----------

def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(path, data):
    # ensure_ascii=False keeps Hebrew and ₪ readable in the file
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------- Things the code knows better than the LLM ----------

def update_line_dates(lines, old_dates, today):
    """A line we already know keeps its date. A new or changed line gets today's."""
    return {line: old_dates.get(line, today) for line in lines if line.strip()}


def find_heading(lines, line_number):
    """Walk up from the line until we meet a heading."""
    for line in reversed(lines[:line_number]):
        if line.startswith("#"):
            return line.lstrip("# ")
    return ""


def find_line(lines, item):
    """The LLM's line number can be a little off. Among the lines near it, pick
    the one that shares the most words with the item. Return its index."""
    item_words = set(re.findall(r"\w+", f"{item.title} {item.summary}".lower()))
    guess = item.line - 1
    nearby = [
        i for i in range(max(0, guess - 4), min(len(lines), guess + 5))
        if lines[i].strip() and not lines[i].startswith("#")  # skip empty lines and headings
    ]

    def score(i):
        shared = item_words & set(re.findall(r"\w+", lines[i].lower()))
        return len(shared), -abs(i - guess)  # equal words: the closest line wins

    return max(nearby, key=score, default=None)


def make_row(item, tool, path, lines, dates):
    """Turn one item from the LLM into a table row, with its source and date."""
    index = find_line(lines, item)
    if index is None:
        return None  # the LLM gave a line that does not exist

    row = item.model_dump(exclude={"line"})
    row["source"] = {
        "tool": tool,
        "file": path.name,
        "heading": find_heading(lines, index + 1),
        "line": index + 1,
        "text": lines[index].strip(),
    }
    row["first_seen"] = dates[lines[index]]
    return row


# ---------- The LLM's part ----------

def extract_items(llm, file_name, lines):
    """One LLM call: a whole file goes in, an ExtractedItems object comes out."""
    numbered_text = "\n".join(f"{i}: {line}" for i, line in enumerate(lines, start=1))
    return llm.structured_predict(
        ExtractedItems,
        EXTRACT_PROMPT,
        llm_kwargs={"response_format": {"type": "json_object"}},
        file_name=file_name,
        numbered_text=numbered_text,
    )


# ---------- Going over all the files ----------

def run(llm, read_all=False, today=None):
    today = today or date.today().isoformat()
    data = load_json(OUTPUT_FILE, {"files": {}, "items": {t: [] for t in TABLES}})
    all_dates = load_json(DATES_FILE, {})
    files = [
        (path, tool)
        for folder, tool in FOLDERS.items()
        for path in sorted(Path(folder).rglob("*.md"))
    ]
    if not files:
        raise SystemExit("No md files found. Run this from the RAG-LLAMAINDEX folder.")

    def replace_rows(tool, file_name, new_rows):
        """Take out the file's old rows and put in the new ones."""
        for table in TABLES:
            kept = [
                row for row in data["items"][table]
                if (row["source"]["tool"], row["source"]["file"]) != (tool, file_name)
            ]
            data["items"][table] = kept + new_rows.get(table, [])

    # Forget files that were deleted since the last run
    current = {path.as_posix() for path, _ in files}
    for key in set(data["files"]) - current:
        info = data["files"].pop(key)
        replace_rows(info["tool"], Path(key).name, {})
        all_dates.pop(key, None)
        print(f"{key}: deleted, removed its rows")

    for path, tool in files:
        key = path.as_posix()
        text = path.read_text(encoding="utf-8")
        file_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

        # The hash is a fingerprint of the text: same hash = nothing changed
        if not read_all and data["files"].get(key, {}).get("hash") == file_hash:
            print(f"{key}: no change, skipped")
            continue

        lines = text.splitlines()
        dates = update_line_dates(lines, all_dates.get(key, {}), today)
        all_dates[key] = dates
        save_json(DATES_FILE, all_dates)

        try:
            found = extract_items(llm, path.name, lines)
        except ValueError as error:
            # The LLM's reply did not fit the schema. The other files can go on.
            print(f"{key}: FAILED, run again to retry. {str(error)[:200]}")
            continue

        rows = {}
        for table in TABLES:
            made = [make_row(item, tool, path, lines, dates) for item in getattr(found, table)]
            rows[table] = [row for row in made if row is not None]
            if None in made:
                print(f"  {key}: left out {made.count(None)} {table} with a wrong line number")
        replace_rows(tool, path.name, rows)

        data["files"][key] = {"tool": tool, "hash": file_hash, "read_on": today}
        data["generated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        save_json(OUTPUT_FILE, data)  # after every file, so a crash loses nothing
        print(f"{key}: " + ", ".join(f"{len(rows[t])} {t}" for t in TABLES))

    print("\nIn the tables now: " + ", ".join(f"{len(data['items'][t])} {t}" for t in TABLES))
    return data


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    from netfree_unstrict_ssl import unstrict_ssl
    unstrict_ssl()

    from llama_index.core.types import PydanticProgramMode
    from llama_index.llms.cohere import Cohere

    llm = Cohere(
        api_key=os.environ["COHERE_API_KEY"],
        model="command-a-03-2025",
        temperature=0,
        # Write the schema into the prompt and check the reply against it
        pydantic_program_mode=PydanticProgramMode.LLM,
    )
    run(llm, read_all="--all" in sys.argv)
