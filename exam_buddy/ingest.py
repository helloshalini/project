import random
import fitz  # PyMuPDF
import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

CHROMA_PATH = "chroma_db"
COLLECTION_NAME = "study_materials"

# Loaded once; downloads about 90 MB the first time
_embedder = SentenceTransformer("all-MiniLM-L6-v2")

_client = chromadb.PersistentClient(path=CHROMA_PATH)
_collection = _client.get_or_create_collection(
    name=COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"},
)

_splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=150)


def extract_pages(file_bytes: bytes, filename: str):
    """Return a list of (page_number, text) from a PDF or TXT file."""
    pages = []
    if filename.lower().endswith(".pdf"):
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        for i, page in enumerate(doc, start=1):
            text = page.get_text().strip()
            if text:
                pages.append((i, text))
    else:  # plain text notes
        text = file_bytes.decode("utf-8", errors="ignore").strip()
        if text:
            pages.append((1, text))
    return pages


def ingest_file(file_bytes: bytes, filename: str) -> int:
    """Chunk, embed and store a file. Returns the number of chunks added."""
    pages = extract_pages(file_bytes, filename)
    if not pages:
        return 0  # likely a scanned PDF with no text

    delete_file(filename)  # replace any older version of the same file

    documents, metadatas, ids = [], [], []
    for page_no, text in pages:
        for j, chunk in enumerate(_splitter.split_text(text)):
            documents.append(chunk)
            metadatas.append({"file": filename, "page": page_no})
            ids.append(f"{filename}-p{page_no}-c{j}")

    embeddings = _embedder.encode(documents).tolist()
    _collection.add(
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids,
    )
    return len(documents)


def list_files():
    data = _collection.get(include=["metadatas"])
    return sorted({m["file"] for m in data["metadatas"]})


def delete_file(filename: str):
    _collection.delete(where={"file": filename})


def search(query: str, k: int = 5):
    """Top-k most similar chunks as dicts with text, file and page."""
    if _collection.count() == 0:
        return []
    q_emb = _embedder.encode([query]).tolist()
    res = _collection.query(query_embeddings=q_emb, n_results=k)
    return [
        {"text": doc, "file": meta["file"], "page": meta["page"]}
        for doc, meta in zip(res["documents"][0], res["metadatas"][0])
    ]


# ---- helpers used in later phases ----

def sample_chunks(n: int = 6):
    """n random chunks (for questions when no topic is given)."""
    data = _collection.get(include=["documents", "metadatas"])
    items = list(zip(data["documents"], data["metadatas"]))
    if not items:
        return []
    items = random.sample(items, min(n, len(items)))
    return [{"text": d, "file": m["file"], "page": m["page"]} for d, m in items]


def get_page_chunks(filename: str, page: int):
    """All chunks from one page of one file."""
    data = _collection.get(
        where={"$and": [{"file": filename}, {"page": page}]},
        include=["documents", "metadatas"],
    )
    return [
        {"text": d, "file": m["file"], "page": m["page"]}
        for d, m in zip(data["documents"], data["metadatas"])
    ]


def get_file_pages(filename: str, start: int = 1, end: int = 10**6):
    """Return [(page_no, full_page_text)] for a file, in page order."""
    data = _collection.get(where={"file": filename}, include=["documents", "metadatas"])
    rows = []
    for id_, doc, meta in zip(data["ids"], data["documents"], data["metadatas"]):
        if start <= meta["page"] <= end:
            rows.append((meta["page"], int(id_.rsplit("-c", 1)[1]), doc))
    rows.sort()
    pages = {}
    for page, _, doc in rows:
        pages.setdefault(page, []).append(doc)
    return [(p, "\n".join(texts)) for p, texts in sorted(pages.items())]