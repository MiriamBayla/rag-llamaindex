import os
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from netfree_unstrict_ssl import unstrict_ssl
unstrict_ssl()

import gradio as gr
from llama_index.core import VectorStoreIndex
from llama_index.core.types import PydanticProgramMode
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.llms.cohere import Cohere
from llama_index.vector_stores.pinecone import PineconeVectorStore
from pinecone import Pinecone

from rag_workflow import RagWorkflow

if not Path("extracted.json").exists():
    raise SystemExit("extracted.json is missing. Run this first: uv run extract.py")

COHERE_API_KEY = os.environ["COHERE_API_KEY"]

# Same model as in prepare.py, but "search_query" because now we embed questions
embed_model = CohereEmbedding(
    api_key=COHERE_API_KEY,
    model_name="embed-multilingual-v3.0",
    input_type="search_query",
)
llm = Cohere(
    api_key=COHERE_API_KEY,
    model="command-a-03-2025",
    temperature=0,
    # Same setting as in extract.py: needed for filling in a TableQuery
    pydantic_program_mode=PydanticProgramMode.LLM,
)

# Connect to the vectors that prepare.py saved
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
vector_store = PineconeVectorStore(
    pinecone_index=pc.Index("first"), namespace="agent-docs"
)
index = VectorStoreIndex.from_vector_store(vector_store, embed_model=embed_model)

# timeout: stop with an error if one question takes more than 2 minutes
workflow = RagWorkflow(
    retriever=index.as_retriever(similarity_top_k=6), llm=llm, timeout=120
)


async def answer(message, history):
    return await workflow.run(question=message)


# Hebrew paragraphs go right to left and English ones left to right
CSS = """
h1, .prose { direction: rtl; }
.message p, .message li { unicode-bidi: plaintext; text-align: start; }
"""

demo = gr.ChatInterface(
    fn=answer,
    title="RAG תגיד לי רגע...",
    description="שאלות ותשובות על קבצי התיעוד של Kiro ושל Claude Code",
    chatbot=gr.Chatbot(rtl=True, height=600, label="צ'אט"),
    textbox=gr.Textbox(placeholder="מה תרצו לדעת?", rtl=True),
    examples=[
        "מה הצבע העיקרי שנבחר לדיזיין של המערכת?",
        "לאילו שפות הוחלט לתרגם את הכיתובים בממשק?",
        "תן לי רשימה של כל ההחלטות הטכניות שהתקבלו בפרויקט.",
        "מה ההנחיה העדכנית לגבי שימוש ב-RTL בממשק?",
        "אילו דברים סומנו כרגישים בשבוע האחרון?",
    ],
)

if __name__ == "__main__":
    demo.launch(css=CSS)
