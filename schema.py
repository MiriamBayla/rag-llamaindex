"""The three tables: what one row of each table looks like.

The LLM reads these classes, including the descriptions, to know what to fill in.
"""
from typing import Literal

from pydantic import BaseModel, Field


class Decision(BaseModel):
    title: str = Field(description="Short name. If the text gives an ID, start with it, like 'DEC-04: ...'")
    summary: str = Field(description="What was chosen, in one sentence")
    reason: str = Field(description="Why, if the text says so. Otherwise an empty string")
    line: int = Field(description="Number of the line that states the decision")


class Rule(BaseModel):
    title: str = Field(description="Short name")
    summary: str = Field(description="What to always do or never do, in one sentence")
    scope: str = Field(description="The part of the project it applies to, in one or two words, like 'ui' or 'testing'")
    line: int = Field(description="Number of the line that states the rule")


class WarningItem(BaseModel):
    title: str = Field(description="Short name. If the text gives an ID, start with it, like 'WARN-04: ...'")
    summary: str = Field(description="What to be careful with and what can go wrong, in one or two sentences")
    severity: Literal["high", "medium", "low", "unknown"] = Field(
        description="Only if the text says it. Otherwise 'unknown'"
    )
    line: int = Field(description="Number of the line that states the warning")


class ExtractedItems(BaseModel):
    """Everything found in one file. A list can be empty."""
    decisions: list[Decision]
    rules: list[Rule]
    warnings: list[WarningItem]
