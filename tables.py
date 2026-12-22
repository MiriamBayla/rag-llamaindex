"""Stage 3, part 2: ask a precise question of the three tables.

The LLM fills in a TableQuery, like a search form with filters.
run_query is plain code that returns every row that fits the form.
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

# Words that describe the kind of row and not its topic. As a filter they would
# hide good rows: most warnings don't contain the word "sensitive".
GENERAL_WORDS = set(
    "decision decisions rule rules guideline guidelines instruction instructions "
    "warning warnings sensitive sensitivity risk risks risky dangerous caution careful "
    "important technical tech project projects system software app application "
    "item items thing things list all latest current new recent added marked "
    "do don t not touch".split()
)


class TableQuery(BaseModel):
    tables: list[Literal["decisions", "rules", "warnings"]] = Field(
        description="Which tables to read. Usually one", min_length=1
    )
    keywords: list[str] = Field(
        description="Only if the question is about one topic: a few words that rows on "
        "this topic would contain, in English, like ['rtl', 'right-to-left']. "
        "Do not write words for the kind of row, like 'technical', 'decision' or "
        "'sensitive'. Empty list = rows on all topics"
    )
    severity: Literal["any", "high", "medium", "low"] = Field(
        description="Only for warnings, and only if the question asks for it. Otherwise 'any'"
    )
    tool: Literal["any", "kiro", "claude_code"] = Field(
        description="Only if the question names one of these tools. Otherwise 'any'"
    )
    last_days: int = Field(
        description="Only if the question gives a period of time, like 7 for 'the last week'. "
        "Otherwise 0",
        ge=0,
    )

    @field_validator("keywords")
    @classmethod
    def keep_topic_words(cls, keywords):
        """Remove keywords made only of general words, even if the LLM wrote them."""
        return [
            keyword for keyword in keywords
            if set(re.findall(r"\w+", keyword.lower())) - GENERAL_WORDS
        ]


def load_items(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))["items"]


def has_keyword(row, keywords):
    text = " ".join([
        row["title"], row["summary"], row.get("scope", ""),
        row["source"]["heading"], row["source"]["text"],
    ])
    # \b = start of a word, so "ui" does not match "build"
    return any(re.search(r"\b" + re.escape(word.strip()), text, re.IGNORECASE) for word in keywords)


def run_query(items, query, today=None):
    """Return every row that passes all the filters, newest first."""
    today = today or date.today()
    first_day = (today - timedelta(days=query.last_days)).isoformat()

    rows = []
    for table in dict.fromkeys(query.tables):  # each table once
        for row in items[table]:
            if query.keywords and not has_keyword(row, query.keywords):
                continue
            if query.severity != "any" and row.get("severity") != query.severity:
                continue
            if query.tool != "any" and row["source"]["tool"] != query.tool:
                continue
            if query.last_days and row["first_seen"] < first_day:
                continue
            rows.append({"table": table, **row})
    # Sort by place in the files first, then by date. The second sort keeps
    # the order of the first one for rows with the same date.
    rows.sort(key=lambda row: (row["source"]["tool"], row["source"]["file"], row["source"]["line"]))
    rows.sort(key=lambda row: row["first_seen"], reverse=True)
    return rows


def rows_to_markdown(rows):
    """Write every row for the user. The LLM is not involved, so none can go missing."""
    lines = []
    for number, row in enumerate(rows, start=1):
        source = row["source"]
        lines.append(
            f"{number}. **{row['title']}**: {row['summary']} "
            f"_({source['tool']} / {source['file']}, line {source['line']}, "
            f"first seen {row['first_seen']})_"
        )
    return "\n".join(lines)


def rows_to_text(rows):
    """Write the rows as numbered lines that the LLM can read."""
    lines = []
    for number, row in enumerate(rows, start=1):
        parts = [f"{number}. [{row['table']}] {row['title']}: {row['summary']}"]
        if row.get("reason"):
            parts.append(f"Reason: {row['reason']}")
        if row.get("severity"):
            parts.append(f"Severity: {row['severity']}")
        source = row["source"]
        parts.append(f"First seen: {row['first_seen']}")
        parts.append(f"Source: {source['tool']} / {source['file']}, line {source['line']}")
        lines.append(" | ".join(parts))
    return "\n".join(lines)
