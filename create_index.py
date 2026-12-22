import os
from dotenv import load_dotenv
load_dotenv()

from netfree_unstrict_ssl import unstrict_ssl
unstrict_ssl()

from pinecone import Pinecone, ServerlessSpec

pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])

if pc.has_index("first"):
    print("Index already exists")
else:
    pc.create_index(
        name="first",
        dimension=1024,
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
    )
    print("Index created")

info = pc.describe_index("first")
print("dimension:", info.dimension, "metric:", info.metric)
