"""Stage 3: the event-driven workflow, now with two ways to find an answer.

choose_route decides: search the text (as in stage 2) or read the three tables.

Each @step receives one Event and returns another Event.
The type of the returned Event decides which step runs next.
"""
import asyncio
from datetime import date

from llama_index.core import PromptTemplate, get_response_synthesizer
from llama_index.core.llms import ChatMessage
from llama_index.core.output_parsers.base import OutputParserException
from llama_index.core.schema import NodeWithScore
from llama_index.core.selectors import LLMSingleSelector
from llama_index.core.tools import ToolMetadata
from llama_index.core.workflow import (
    Context, Event, StartEvent, StopEvent, Workflow, step,
)
from pydantic import BaseModel

from tables import TableQuery, load_items, rows_to_markdown, rows_to_text, run_query

MIN_SCORE = 0.25        # chunks below this score are thrown away
CONFIDENT_SCORE = 0.45  # if the best chunk is below this, search again
MAX_SEARCHES = 2        # the first search + one more try

# The router's two choices. The LLM decides by reading these descriptions.
SEARCH, TABLES = 0, 1
ROUTES = [
    ToolMetadata(
        name="search",
        description="Search the text of the files. Best for explaining or finding one "
        "specific thing: how something works, how to install or run it, "
        "what a color, price or setting is. Also for anything that is not "
        "about decisions, rules or warnings.",
    ),
    ToolMetadata(
        name="tables",
        description="Read tables of all the decisions, rules and warnings, with dates. "
        "Best for complete lists, for the latest or current rule about a topic, "
        "for what is sensitive or must not be touched, and for what was added "
        "in a period of time.",
    ),
]

ANSWER_PROMPT = PromptTemplate(
    "Below is text from the documentation files of a software project.\n"
    "---------------------\n"
    "{context_str}\n"
    "---------------------\n"
    "Answer the question using only this text, not prior knowledge.\n"
    "If the text does not contain the answer, reply only with: NOT_FOUND\n"
    "Write the answer in the same language as the question.\n"
    "Question: {query_str}\n"
    "Answer: "
)

REWRITE_PROMPT = (
    "You help search the documentation files of a software project "
    "(decisions, specs, rules, tasks).\n"
    "The searches so far did not find a good answer.\n"
    "Write one new short search phrase that looks from a different angle. "
    "Use words that the files themselves would probably use.\n"
    "The files are in English, so write the phrase in English.\n"
    "Do not answer the question. Reply only with the search phrase.\n\n"
    "Question: {question}\n"
    "Already searched: {searches}\n"
)


QUERY_PROMPT = PromptTemplate(
    "Three tables hold the decisions, rules and warnings of a software project.\n"
    "Fill in a query that finds the rows needed to answer the question.\n"
    "The tables are in English, so write the keywords in English, "
    "even if the question is in another language.\n"
    "Filter only by what the question really asks. Generate a JSON object.\n"
    "Today is {today}.\n"
    "Question: {question}\n"
)

TABLE_ANSWER_PROMPT = (
    "Today is {today}. An app looked for table rows that fit a question about "
    "software projects. It found {count} rows{period}. "
    "The app already applied the filters, so do not check them again.\n"
    "{date_note}\n"
    "---------------------\n"
    "{rows}\n"
    "---------------------\n"
    "Answer the question in 1 to 3 sentences, using only these rows.\n"
    "The app prints the full list of rows under your answer, "
    "so do not list the rows yourself and do not mention row numbers.\n"
    "Write in the same language as the question.\n"
    "Write only the final answer, without explaining how you reached it.\n"
    "{not_found_note}"
    "Question: {question}\n"
    "Answer: "
)


# ---------- Events: what one step hands to the next ----------

class QuestionEvent(StartEvent):
    question: str


class RouteEvent(Event):
    pass


class TablesEvent(Event):
    pass


class QueryReadyEvent(Event):
    query: TableQuery


class RowsReadyEvent(Event):
    rows: list[dict]
    query: TableQuery


class SearchEvent(Event):
    query: str


class ResultsEvent(Event):
    chunks: list[NodeWithScore]


class SearchAgainEvent(Event):
    reason: str


class ChunksReadyEvent(Event):
    chunks: list[NodeWithScore]


class DraftEvent(Event):
    text: str
    chunks: list[NodeWithScore]


# ---------- State: what must be remembered during the whole run ----------

class RagState(BaseModel):
    question: str = ""
    searches: list[str] = []                  # every query we already tried
    chunks: dict[str, NodeWithScore] = {}     # good chunks from all searches, by id


# ---------- Small helpers ----------

# Errors that mean "the LLM's reply was not in the form we asked for".
# Errors from Cohere itself, such as a used-up limit, are not in this list.
BAD_REPLY = (ValueError, KeyError, TypeError, AttributeError, IndexError, OutputParserException)


def source_name(chunk):
    return f"{chunk.metadata['tool']} / {chunk.metadata['file_name']}"


def is_complete(chunk):
    """A chunk is usable only if it has text, a score, and a known source."""
    return bool(
        chunk.text.strip()
        and chunk.score is not None
        and chunk.metadata.get("tool")
        and chunk.metadata.get("file_name")
    )


# ---------- The workflow ----------

class RagWorkflow(Workflow):
    def __init__(self, retriever, llm, tables_file="extracted.json", **kwargs):
        super().__init__(**kwargs)
        self.retriever = retriever
        self.llm = llm
        self.tables_file = tables_file
        self.selector = LLMSingleSelector.from_defaults(llm=llm)
        self.synthesizer = get_response_synthesizer(
            llm=llm, response_mode="compact", text_qa_template=ANSWER_PROMPT
        )

    @step
    async def check_question(
        self, ctx: Context[RagState], ev: QuestionEvent
    ) -> RouteEvent | StopEvent:
        """Validation: is there a question at all?"""
        question = ev.question.strip()
        if not any(char.isalnum() for char in question):
            return StopEvent(result="נא להקליד שאלה.")

        print("\nQuestion:", question)
        async with ctx.store.edit_state() as state:
            state.question = question
        return RouteEvent()

    @step
    async def choose_route(
        self, ctx: Context[RagState], ev: RouteEvent
    ) -> SearchEvent | TablesEvent:
        """Routing: ask the LLM which of the two ROUTES fits the question."""
        state = await ctx.store.get_state()
        try:
            result = await asyncio.to_thread(
                self.selector.select, ROUTES, state.question
            )
            choice = result.selections[0]
        except BAD_REPLY:
            print("Route: search (the router's reply was unclear)")
            return SearchEvent(query=state.question)

        if choice.index == TABLES:
            print("Route: tables, because:", choice.reason)
            return TablesEvent()
        print("Route: search, because:", choice.reason)
        return SearchEvent(query=state.question)

    # ----- Route 1: the tables (new in stage 3) -----

    @step
    async def write_query(
        self, ctx: Context[RagState], ev: TablesEvent
    ) -> QueryReadyEvent | SearchEvent:
        """Ask the LLM to turn the question into a TableQuery."""
        state = await ctx.store.get_state()
        try:
            query = await asyncio.to_thread(
                self.llm.structured_predict,
                TableQuery,
                QUERY_PROMPT,
                llm_kwargs={"response_format": {"type": "json_object"}},
                question=state.question,
                today=date.today().isoformat(),
            )
        except BAD_REPLY:
            print("The query did not fit the schema, searching instead")
            return SearchEvent(query=state.question)
        print("Query:", query.model_dump())
        return QueryReadyEvent(query=query)

    @step
    async def read_tables(
        self, ctx: Context[RagState], ev: QueryReadyEvent
    ) -> RowsReadyEvent | SearchEvent | StopEvent:
        """Run the query. This is plain code, so no row can be missed."""
        rows = run_query(load_items(self.tables_file), ev.query)
        print("Rows found:", len(rows))
        if rows:
            return RowsReadyEvent(rows=rows, query=ev.query)
        if ev.query.last_days:
            # For a question about time, "nothing" is a real answer
            return StopEvent(
                result=f"לא נמצא פריט כזה שהופיע לראשונה ב־{ev.query.last_days} הימים האחרונים."
            )
        state = await ctx.store.get_state()
        return SearchEvent(query=state.question)

    @step
    async def write_table_answer(
        self, ctx: Context[RagState], ev: RowsReadyEvent
    ) -> SearchEvent | StopEvent:
        """The LLM writes a short answer. The code adds the full list of rows."""
        state = await ctx.store.get_state()
        last_days = ev.query.last_days
        newest, oldest = ev.rows[0]["first_seen"], ev.rows[-1]["first_seen"]
        # No topic to filter by = a whole table was asked for, so the rows are
        # the answer. The same is true for a question about a period of time.
        rows_are_the_answer = bool(last_days) or not ev.query.keywords

        # Tell the LLM the facts that the code already knows
        prompt = TABLE_ANSWER_PROMPT.format(
            today=date.today().isoformat(),
            count=len(ev.rows),
            period=f" first seen in the last {last_days} days" if last_days else "",
            date_note=(
                f"All the rows were first seen on {newest}, so none is newer than another."
                if newest == oldest
                else "The rows are sorted from newest to oldest. "
                "If two rows disagree, the newer one is the current one."
            ),
            rows=rows_to_text(ev.rows),
            not_found_note="" if rows_are_the_answer else (
                "If the rows have nothing to do with the question, "
                "reply only with: NOT_FOUND\n"
            ),
            question=state.question,
        )
        messages = [ChatMessage(role="user", content=prompt)]
        response = await asyncio.to_thread(self.llm.chat, messages)
        answer = (response.message.content or "").strip()
        if not answer or answer.startswith("NOT_FOUND"):
            if not rows_are_the_answer:
                print("The rows did not contain the answer, searching instead")
                return SearchEvent(query=state.question)
            answer = "אלה כל הפריטים שנמצאו:"

        sources = sorted({f"{r['source']['tool']} / {r['source']['file']}" for r in ev.rows})
        answer += f"\n\n**שורות שנמצאו: {len(ev.rows)}**"
        if ev.query.keywords:
            # Show the filter, so the user can see why the list is not longer
            answer += f"\n\nסינון לפי מילים: {', '.join(ev.query.keywords)}"
        answer += f"\n\n{rows_to_markdown(ev.rows)}"
        if last_days:
            answer += (
                "\n\n_התאריך הוא היום שבו השורה נקלטה לראשונה, "
                "ולא היום שבו התקבלה ההחלטה._"
            )
        return StopEvent(result=f"{answer}\n\n**מקורות:** " + ", ".join(sources))

    # ----- Route 2: semantic search (same as in stage 2) -----

    @step
    async def search(
        self, ctx: Context[RagState], ev: SearchEvent
    ) -> ResultsEvent:
        """Find the chunks closest to the query in Pinecone."""
        print("Searching:", ev.query)
        async with ctx.store.edit_state() as state:
            state.searches.append(ev.query)
        # to_thread lets this slow call run without freezing the app
        chunks = await asyncio.to_thread(self.retriever.retrieve, ev.query)
        return ResultsEvent(chunks=chunks)

    @step
    async def check_results(
        self, ctx: Context[RagState], ev: ResultsEvent
    ) -> ChunksReadyEvent | SearchAgainEvent | StopEvent:
        """Validation: missing data, no results, low confidence."""
        async with ctx.store.edit_state() as state:
            for chunk in ev.chunks:
                if not is_complete(chunk):
                    print("  skipped: a chunk with missing data")
                elif chunk.score < MIN_SCORE:
                    print(f"  {chunk.score:.2f} dropped: {source_name(chunk)}")
                else:
                    print(f"  {chunk.score:.2f} kept: {source_name(chunk)}")
                    # The same chunk can come back twice: keep its best score
                    old = state.chunks.get(chunk.node_id)
                    if old is None or chunk.score > old.score:
                        state.chunks[chunk.node_id] = chunk

            chunks = sorted(state.chunks.values(), key=lambda c: c.score, reverse=True)
            can_search_again = len(state.searches) < MAX_SEARCHES

        confident = bool(chunks) and chunks[0].score >= CONFIDENT_SCORE
        if not confident and can_search_again:
            reason = "low confidence" if chunks else "no results"
            return SearchAgainEvent(reason=reason)
        if not chunks:
            return StopEvent(result="לא מצאתי שום דבר על זה בקבצים.")
        return ChunksReadyEvent(chunks=chunks)

    @step
    async def rewrite_query(
        self, ctx: Context[RagState], ev: SearchAgainEvent
    ) -> SearchEvent:
        """Ask the LLM for a search phrase from a different angle."""
        print("Searching again, because:", ev.reason)
        state = await ctx.store.get_state()
        prompt = REWRITE_PROMPT.format(
            question=state.question, searches="; ".join(state.searches)
        )
        messages = [ChatMessage(role="user", content=prompt)]
        response = await asyncio.to_thread(self.llm.chat, messages)
        new_query = (response.message.content or "").strip().strip('"')
        # If the LLM returned nothing, fall back to the original question
        return SearchEvent(query=new_query or state.question)

    @step
    async def write_answer(
        self, ctx: Context[RagState], ev: ChunksReadyEvent
    ) -> DraftEvent:
        """Ask the LLM to write an answer from the chunks."""
        state = await ctx.store.get_state()
        response = await asyncio.to_thread(
            self.synthesizer.synthesize, state.question, nodes=ev.chunks
        )
        return DraftEvent(text=str(response).strip(), chunks=ev.chunks)

    @step
    async def check_answer(
        self, ctx: Context[RagState], ev: DraftEvent
    ) -> SearchAgainEvent | StopEvent:
        """Validation: did the LLM really find an answer in the chunks?"""
        state = await ctx.store.get_state()
        if not ev.text or ev.text.startswith("NOT_FOUND"):
            if len(state.searches) < MAX_SEARCHES:
                return SearchAgainEvent(reason="the chunks did not contain the answer")
            return StopEvent(result="לא מצאתי לזה תשובה בקבצים.")

        answer = ev.text
        best_score = ev.chunks[0].score
        if best_score < CONFIDENT_SCORE:
            answer += (
                f"\n\n_רמת ביטחון נמוכה: הציון הגבוה ביותר היה {best_score:.2f}, "
                "ולכן כדאי לבדוק את המקורות._"
            )
        sources = sorted({source_name(chunk) for chunk in ev.chunks})
        return StopEvent(result=f"{answer}\n\n**מקורות:** " + ", ".join(sources))
