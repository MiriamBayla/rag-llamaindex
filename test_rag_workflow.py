"""Tests for the workflow paths. They use a fake search and a fake LLM,
so they need no API keys and no internet."""
import asyncio
import json
from datetime import date, timedelta

import pytest
from llama_index.core.llms import CompletionResponse, CustomLLM, LLMMetadata
from llama_index.core.schema import NodeWithScore, TextNode

from extract import find_line, make_row, update_line_dates
from rag_workflow import RagWorkflow
from schema import Decision, Rule
from tables import TableQuery, run_query

TO_SEARCH = '[{"choice": 1, "reason": "specific"}]'
TO_TABLES = '[{"choice": 2, "reason": "a list"}]'


def chunk(id, score, text="some text", tool="claude_code", file_name="decisions.md"):
    metadata = {"tool": tool, "file_name": file_name}
    return NodeWithScore(node=TextNode(id_=id, text=text, metadata=metadata), score=score)


class FakeRetriever:
    """Returns the prepared results, one list per search."""
    def __init__(self, *results):
        self.results = list(results)
        self.queries = []

    def retrieve(self, query):
        self.queries.append(query)
        return self.results.pop(0)


class FakeLLM(CustomLLM):
    """Returns the prepared replies, one per call, and remembers the prompts."""
    replies: list[str]
    prompts: list[str] = []

    @property
    def metadata(self):
        return LLMMetadata()

    def complete(self, prompt, **kwargs):
        self.prompts.append(prompt)
        return CompletionResponse(text=self.replies.pop(0))

    def stream_complete(self, prompt, **kwargs):
        raise NotImplementedError


def ask(question, retriever, llm):
    async def run():
        return await RagWorkflow(retriever=retriever, llm=llm).run(question=question)
    return asyncio.run(run())


@pytest.mark.parametrize("question", ["", "   ", "?!"])
def test_empty_question_stops_before_searching(question):
    retriever, llm = FakeRetriever(), FakeLLM(replies=[])
    assert ask(question, retriever, llm) == "נא להקליד שאלה."
    assert retriever.queries == []


def test_good_results_are_answered_after_one_search():
    retriever = FakeRetriever([chunk("a", 0.77), chunk("b", 0.10, file_name="spec.md")])
    result = ask("Main colors?", retriever, FakeLLM(replies=[TO_SEARCH, "Yellow and red."]))
    assert result == "Yellow and red.\n\n**מקורות:** claude_code / decisions.md"
    assert retriever.queries == ["Main colors?"]


def test_low_confidence_searches_again_and_keeps_both_results():
    retriever = FakeRetriever(
        [chunk("a", 0.31, text="bun run dev", tool="kiro", file_name="tech.md")],
        [chunk("b", 0.55, text="DEC-01 one HTML file")],
    )
    llm = FakeLLM(replies=[TO_SEARCH, "project decisions and reasons", "One HTML file."])
    result = ask("List the decisions", retriever, llm)
    assert retriever.queries == ["List the decisions", "project decisions and reasons"]
    assert "bun run dev" in llm.prompts[2] and "DEC-01" in llm.prompts[2]
    assert "List the decisions" in llm.prompts[2]  # answers the original question
    assert "רמת ביטחון נמוכה" not in result


def test_still_low_after_two_searches_adds_a_warning():
    retriever = FakeRetriever([chunk("a", 0.31)], [chunk("a", 0.33)])
    result = ask("List the decisions", retriever, FakeLLM(replies=[TO_SEARCH, "other words", "Some."]))
    assert "הציון הגבוה ביותר היה 0.33" in result
    assert len(retriever.queries) == 2


def test_no_results_twice_says_so_without_writing_an_answer():
    retriever = FakeRetriever([], [chunk("a", 0.05)])
    llm = FakeLLM(replies=[TO_SEARCH, "other words"])
    result = ask("Pizza recipe?", retriever, llm)
    assert result == "לא מצאתי שום דבר על זה בקבצים."
    assert len(llm.prompts) == 2  # only the route and the rewrite


def test_chunks_with_missing_data_are_skipped():
    retriever = FakeRetriever(
        [chunk("a", 0.9, text=" "), chunk("b", 0.9, tool=""), chunk("c", None), chunk("d", 0.5)]
    )
    llm = FakeLLM(replies=[TO_SEARCH, "Fine."])
    assert ask("Anything?", retriever, llm).startswith("Fine.")
    assert len(retriever.queries) == 1


def test_answer_not_in_chunks_searches_again():
    retriever = FakeRetriever([chunk("a", 0.6)], [chunk("b", 0.7)])
    llm = FakeLLM(replies=[TO_SEARCH, "NOT_FOUND", "other words", "Found it."])
    assert ask("Anything?", retriever, llm).startswith("Found it.")


def test_answer_not_found_twice_stops():
    retriever = FakeRetriever([chunk("a", 0.6)], [chunk("b", 0.7)])
    llm = FakeLLM(replies=[TO_SEARCH, "NOT_FOUND", "other words", "NOT_FOUND"])
    assert ask("Anything?", retriever, llm) == "לא מצאתי לזה תשובה בקבצים."


def test_empty_rewrite_falls_back_to_the_question():
    retriever = FakeRetriever([], [chunk("a", 0.6)])
    ask("Anything?", retriever, FakeLLM(replies=[TO_SEARCH, "", "Fine."]))
    assert retriever.queries == ["Anything?", "Anything?"]


# ---------- Stage 3: the tables ----------

TODAY = date.today().isoformat()
OLD = (date.today() - timedelta(days=30)).isoformat()


def row(title, first_seen=OLD, tool="claude_code", **more):
    source = {"tool": tool, "file": "decisions.md", "heading": "", "line": 1, "text": title}
    return {"title": title, "summary": "", "source": source, "first_seen": first_seen, **more}


ITEMS = {
    "decisions": [row(f"DEC-{n:02}") for n in range(1, 13)] + [row("Use Bun", tool="kiro")],
    "rules": [row("Old RTL rule"), row("New RTL rule", TODAY), row("Run the build")],
    "warnings": [row("Kashrut", severity="high"), row("Prices", TODAY, severity="medium")],
}


def query(tables, keywords=(), severity="any", tool="any", last_days=0):
    return TableQuery(tables=tables, keywords=list(keywords), severity=severity,
                      tool=tool, last_days=last_days)


def titles(q):
    return [r["title"] for r in run_query(ITEMS, q)]


def ask_tables(tmp_path, question, retriever, llm):
    file = tmp_path / "extracted.json"
    file.write_text(json.dumps({"items": ITEMS}), encoding="utf-8")

    async def run():
        return await RagWorkflow(retriever, llm, tables_file=file).run(question=question)
    return asyncio.run(run())


def test_query_filters():
    assert len(titles(query(["decisions"]))) == 13
    assert titles(query(["decisions"], tool="kiro")) == ["Use Bun"]
    assert titles(query(["rules"], ["rtl"])) == ["New RTL rule", "Old RTL rule"]  # newest first
    assert titles(query(["rules"], ["ui"])) == []  # "ui" is not found inside "build"
    assert titles(query(["warnings"], severity="high")) == ["Kashrut"]
    assert titles(query(["rules", "warnings"], last_days=7)) == ["New RTL rule", "Prices"]


@pytest.mark.parametrize("keywords, topic_words", [
    (["technical"], []),               # "all the technical decisions"
    (["sensitive"], []),               # "what was marked as sensitive"
    (["Technical decisions", " "], []),
    (["rtl", "right-to-left"], ["rtl", "right-to-left"]),
    (["sensitive", "hours"], ["hours"]),
    (["project structure"], ["project structure"]),
])
def test_general_words_are_not_used_as_a_topic(keywords, topic_words):
    assert query(["decisions"], keywords).keywords == topic_words


def test_technical_decisions_and_sensitive_things_return_every_row(tmp_path):
    # The exact queries that the real LLM wrote and that hid most of the rows
    decisions = '{"tables": ["decisions"], "keywords": ["technical"], "severity": "any", "tool": "any", "last_days": 0}'
    llm = FakeLLM(replies=[TO_TABLES, decisions, "All."])
    result = ask_tables(tmp_path, "תן לי רשימה של כל ההחלטות הטכניות", FakeRetriever(), llm)
    assert "**שורות שנמצאו: 13**" in result

    sensitive = '{"tables": ["warnings"], "keywords": ["sensitive"], "severity": "any", "tool": "any", "last_days": 60}'
    llm = FakeLLM(replies=[TO_TABLES, sensitive, "All."])
    result = ask_tables(tmp_path, "אילו דברים סומנו כרגישים?", FakeRetriever(), llm)
    assert "**שורות שנמצאו: 2**" in result


def test_list_question_gives_the_llm_every_row_without_searching(tmp_path):
    retriever = FakeRetriever()
    llm = FakeLLM(replies=[TO_TABLES, query(["decisions"]).model_dump_json(), "All 13."])
    result = ask_tables(tmp_path, "List all decisions", retriever, llm)
    assert result.startswith("All 13.")
    assert all(f"DEC-{n:02}" in llm.prompts[2] for n in range(1, 13))
    assert retriever.queries == []


def test_whole_table_is_printed_even_if_the_llm_says_not_found(tmp_path):
    # Happened with the real LLM: 63 rows were found, but it replied NOT_FOUND
    retriever = FakeRetriever()
    llm = FakeLLM(replies=[TO_TABLES, query(["decisions"]).model_dump_json(), "NOT_FOUND"])
    result = ask_tables(tmp_path, "תן לי רשימה של כל ההחלטות הטכניות", retriever, llm)
    assert "NOT_FOUND" not in llm.prompts[2]
    assert "NOT_FOUND" not in result
    assert "**שורות שנמצאו: 13**" in result
    assert retriever.queries == []


def test_every_row_is_printed_even_if_the_llm_skips_some(tmp_path):
    llm = FakeLLM(replies=[TO_TABLES, query(["decisions"]).model_dump_json(), "Only DEC-01."])
    result = ask_tables(tmp_path, "List all decisions", FakeRetriever(), llm)
    assert "**שורות שנמצאו: 13**" in result
    assert "\n1. **DEC-01**" in result and "\n13. **Use Bun**" in result
    assert all(result.count(f"**DEC-{n:02}**") == 1 for n in range(1, 13))


def test_time_question_tells_the_llm_the_filter_was_applied(tmp_path):
    llm = FakeLLM(replies=[TO_TABLES, query(["warnings"], last_days=7).model_dump_json(), "One."])
    result = ask_tables(tmp_path, "Warnings from the last week?", FakeRetriever(), llm)
    assert f"Today is {TODAY}" in llm.prompts[2]
    assert "found 1 rows first seen in the last 7 days" in llm.prompts[2]
    assert "NOT_FOUND" not in llm.prompts[2]  # the rows that were found are the answer
    assert "**Prices**" in result and "**Kashrut**" not in result


def test_latest_question_tells_the_llm_if_the_dates_differ(tmp_path):
    def prompt_for(keywords):
        llm = FakeLLM(replies=[TO_TABLES, query(["rules"], keywords).model_dump_json(), "Yes."])
        ask_tables(tmp_path, "Latest rule?", FakeRetriever(), llm)
        return llm.prompts[2]
    assert "sorted from newest to oldest" in prompt_for(["rtl"])
    assert "none is newer than another" in prompt_for(["build"])


def test_nothing_in_a_period_of_time_is_an_answer(tmp_path):
    llm = FakeLLM(replies=[TO_TABLES, query(["decisions"], last_days=7).model_dump_json()])
    result = ask_tables(tmp_path, "New decisions this week?", FakeRetriever(), llm)
    assert result == "לא נמצא פריט כזה שהופיע לראשונה ב־7 הימים האחרונים."


@pytest.mark.parametrize("replies", [
    ["I am not sure"],                                                     # unclear route
    [TO_TABLES, '{"tables": ["recipes"]}'],                                # wrong query
    [TO_TABLES, query(["rules"], ["cake"]).model_dump_json()],             # no rows
    [TO_TABLES, query(["rules"], ["rtl"]).model_dump_json(), "NOT_FOUND"], # not in the rows
])
def test_falls_back_to_search(tmp_path, replies):
    retriever = FakeRetriever([chunk("a", 0.7)])
    result = ask_tables(tmp_path, "Q?", retriever, FakeLLM(replies=[*replies, "Found it."]))
    assert result.startswith("Found it.")
    assert retriever.queries == ["Q?"]


def test_unchanged_lines_keep_their_date():
    dates = update_line_dates(["old line", "", "new line"], {"old line": OLD, "gone": OLD}, TODAY)
    assert dates == {"old line": OLD, "new line": TODAY}


def test_line_number_that_is_a_little_off_is_corrected():
    lines = ["## RTL", "", "- Use logical CSS properties.", "- Keep phone numbers left-to-right."]
    item = {"title": "Logical CSS", "summary": "Use logical CSS properties", "scope": "ui"}
    assert find_line(lines, Rule(**item, line=4)) == 2  # index 2 is line 3
    assert find_line(lines, Rule(**item, line=3)) == 2


def test_row_gets_its_source_from_the_code(tmp_path):
    lines = ["# Decisions", "## DEC-01", "", "Keep one file."]
    dates = update_line_dates(lines, {}, TODAY)
    item = {"title": "DEC-01", "summary": "One file", "reason": ""}
    made = make_row(Decision(**item, line=2), "kiro", tmp_path / "a.md", lines, dates)
    assert made["source"]["line"] == 4  # moved from the heading to the text
    assert made["source"]["heading"] == "DEC-01"
    assert make_row(Decision(**item, line=99), "kiro", tmp_path / "a.md", lines, dates) is None
