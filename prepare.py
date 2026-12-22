import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

from netfree_unstrict_ssl import unstrict_ssl
unstrict_ssl()

from llama_index.core import SimpleDirectoryReader, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import MarkdownNodeParser, SentenceSplitter
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.vector_stores.pinecone import PineconeVectorStore
from pinecone import NotFoundException, Pinecone

# folder name -> the tool that wrote the files
FOLDERS = {
    "kiro-steering": "kiro",
    "claude-code": "claude_code",
}

# 1. Loading
documents = []
for folder, tool in FOLDERS.items():
    reader = SimpleDirectoryReader(
        input_dir=folder,
        required_exts=[".md"],
        file_metadata=lambda path, tool=tool: {
            "tool": tool,
            "file_name": Path(path).name,
        },
    )
    documents.extend(reader.load_data())
print("documents:", len(documents))

# 2. Chunking: first by markdown headings, then by size
sections = MarkdownNodeParser().get_nodes_from_documents(documents)
nodes = SentenceSplitter(chunk_size=500, chunk_overlap=20).get_nodes_from_documents(sections)

# A readable id for every chunk
for i, node in enumerate(nodes):
    node.id_ = f"{node.metadata['tool']}-{node.metadata['file_name']}-{i}"
print("chunks:", len(nodes))
print("example:", nodes[0].metadata)

# 3. Embedding
embed_model = CohereEmbedding(
    api_key=os.environ["COHERE_API_KEY"],
    model_name="embed-multilingual-v3.0",  # supports Hebrew questions too
    input_type="search_document",
)

# 4 + 5. Indexing and saving to Pinecone
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
vector_store = PineconeVectorStore(
    pinecone_index=pc.Index("first"), namespace="agent-docs"
)
# Remove the old chunks first, so text that was changed or deleted in the
# md files does not stay in Pinecone
try:
    vector_store.clear()
except NotFoundException:
    pass  # first run: there is nothing to remove yet
storage_context = StorageContext.from_defaults(vector_store=vector_store)
VectorStoreIndex(nodes, storage_context=storage_context, embed_model=embed_model)
print("Saved to Pinecone")
