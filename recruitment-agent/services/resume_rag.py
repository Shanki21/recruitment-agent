"""Local, recruitment-specific resume RAG pipeline.

Place this file at: recruitment-agent/services/resume_rag.py

The resume files and ChromaDB are stored inside the recruitment-agent project:
    data/resumes/
    data/chroma_db/

This module is intentionally independent of the earlier Rag-Q&A-System project.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import textwrap
from collections import Counter
from pathlib import Path
from typing import Any

import chromadb
from docx import Document
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer


# This file is expected to live in recruitment-agent/services/.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RESUME_DIR = DATA_DIR / "resumes"
CHROMA_DIR = DATA_DIR / "chroma_db"
COLLECTION_NAME = "candidate_resumes"

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
DEFAULT_ALLOWED_ROLES = ["hr_recruiter", "admin"]
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_embedding_model: SentenceTransformer | None = None


def get_collection(
    persist_dir: Path | str | None = None,
    collection_name: str = COLLECTION_NAME,
):
    """Return the recruitment project's own persistent Chroma collection."""
    db_path = Path(persist_dir) if persist_dir else CHROMA_DIR
    db_path.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(db_path))
    return client.get_or_create_collection(name=collection_name)


def get_embedding_model() -> SentenceTransformer:
    """Load the local embedding model once and reuse it."""
    global _embedding_model

    if _embedding_model is None:
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)

    return _embedding_model


def create_embeddings(texts: list[str]) -> list[list[float]]:
    """Create normalized local embeddings for a batch of text chunks."""
    if not texts:
        return []

    vectors = get_embedding_model().encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vectors.tolist()


def create_embedding(text: str) -> list[float]:
    """Create one normalized embedding."""
    return create_embeddings([text])[0]


def tokenize(text: str) -> list[str]:
    """Tokenize text and apply the lightweight normalization used in Milestone 2."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    normalized: list[str] = []

    for token in tokens:
        if token.endswith("ies") and len(token) > 4:
            token = token[:-3] + "y"
        elif token.endswith("s") and len(token) > 3 and not token.endswith("ss"):
            token = token[:-1]
        normalized.append(token)

    return normalized


def load_sidecar_metadata(path: Path) -> dict[str, Any]:
    """Read optional metadata from a companion file such as resume.pdf.json."""
    sidecar = path.with_suffix(path.suffix + ".json")
    if not sidecar.exists():
        return {}

    try:
        metadata = json.loads(sidecar.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in sidecar file: {sidecar}") from exc

    if not isinstance(metadata, dict):
        raise ValueError(f"Sidecar metadata must be a JSON object: {sidecar}")

    return metadata


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse simple Markdown frontmatter, if present."""
    if not text.startswith("---\n"):
        return {}, text

    closing_marker = text.find("\n---", 4)
    if closing_marker == -1:
        return {}, text

    metadata: dict[str, str] = {}
    header = text[4:closing_marker]

    for line in header.splitlines():
        key, separator, value = line.partition(":")
        if separator:
            metadata[key.strip()] = value.strip().strip('"\'')

    body = text[closing_marker + 4 :].lstrip()
    return metadata, body


def load_document(path: Path) -> str:
    """Extract text from PDF, DOCX, TXT or Markdown resume files."""
    extension = path.suffix.lower()

    if extension in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="replace")

    if extension == ".pdf":
        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n\n".join(pages).strip()
        if not text:
            raise ValueError(
                f"No extractable text found in {path.name}. "
                "This may be a scanned PDF and needs OCR before indexing."
            )
        return text

    if extension == ".docx":
        document = Document(str(path))
        parts: list[str] = []

        for paragraph in document.paragraphs:
            content = paragraph.text.strip()
            if not content:
                continue

            style_name = paragraph.style.name if paragraph.style else ""
            heading_match = re.fullmatch(r"Heading (\d+)", style_name)

            if style_name == "Title":
                parts.append(f"# {content}")
            elif heading_match:
                level = int(heading_match.group(1)) + 1
                parts.append(f"{'#' * min(level, 6)} {content}")
            else:
                parts.append(content)

        # Preserve tables because resumes sometimes use them for skills or experience.
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    parts.append(" | ".join(cells))

        text = "\n\n".join(parts).strip()
        if not text:
            raise ValueError(f"No extractable text found in {path.name}.")
        return text

    raise ValueError(f"Unsupported resume format: {extension}")


def split_by_headings(text: str) -> list[tuple[str, str]]:
    """Split Markdown-style headings while retaining their heading path."""
    sections: list[tuple[str, str]] = []
    heading_path: list[str] = []
    section_lines: list[str] = []

    def save_section() -> None:
        body = "\n".join(section_lines).strip()
        if body:
            path = " > ".join(heading_path) or "Overview"
            sections.append((path, body))

    for line in text.splitlines():
        match = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)

        if match:
            save_section()
            section_lines.clear()
            level = len(match.group(1))
            heading = match.group(2).strip()
            heading_path[:] = heading_path[: level - 1]
            heading_path.append(heading)
        else:
            section_lines.append(line)

    save_section()
    return sections or [("Overview", text.strip())]


def pack_section(text: str, max_chars: int = 900) -> list[str]:
    """Pack paragraphs into bounded chunks without splitting normal words."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if current:
                chunks.append(current)
                current = ""

            chunks.extend(
                textwrap.wrap(
                    paragraph,
                    width=max_chars,
                    break_long_words=False,
                    break_on_hyphens=False,
                )
            )
            continue

        candidate = f"{current}\n\n{paragraph}".strip()
        if current and len(candidate) > max_chars:
            chunks.append(current)
            current = paragraph
        else:
            current = candidate

    if current:
        chunks.append(current)

    return chunks


def _safe_candidate_id(value: str) -> str:
    """Normalize an ID for stable Chroma chunk identifiers."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value.strip()).strip("_")
    return cleaned or "candidate_unknown"


def chunk_resume(path: Path, max_chars: int = 900) -> list[dict[str, Any]]:
    """Read and chunk one resume, attaching candidate-level metadata."""
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported resume format: {path.suffix}")

    raw_text = load_document(path)
    frontmatter: dict[str, Any] = {}

    if path.suffix.lower() == ".md":
        frontmatter, raw_text = parse_frontmatter(raw_text)

    # Sidecar JSON takes precedence over Markdown frontmatter.
    metadata = {**frontmatter, **load_sidecar_metadata(path)}

    candidate_id = _safe_candidate_id(
        str(metadata.get("candidate_id") or path.stem)
    )
    candidate_name = str(metadata.get("candidate_name") or "Unknown")

    allowed_roles = metadata.get("allowed_roles", DEFAULT_ALLOWED_ROLES)
    if not isinstance(allowed_roles, list) or not allowed_roles:
        raise ValueError(
            f"allowed_roles must be a non-empty list in metadata for {path.name}"
        )
    allowed_roles = [str(role) for role in allowed_roles]

    sections = split_by_headings(raw_text)
    chunks: list[dict[str, Any]] = []

    try:
        source_file = path.resolve().relative_to(RESUME_DIR.resolve()).as_posix()
    except ValueError:
        source_file = path.name

    source_key = hashlib.sha1(source_file.encode("utf-8")).hexdigest()[:10]

    for heading_path, section_text in sections:
        for content in pack_section(section_text, max_chars=max_chars):
            chunk_index = len(chunks)
            chunks.append(
                {
                    "chunk_id": f"{candidate_id}:{source_key}:{chunk_index}",
                    "candidate_id": candidate_id,
                    "candidate_name": candidate_name,
                    "source_file": source_file,
                    "heading_path": heading_path,
                    "chunk_index": chunk_index,
                    "allowed_roles": allowed_roles,
                    "content": content,
                }
            )

    return chunks


def index_resume_file(
    path: Path | str,
    persist_dir: Path | str | None = None,
) -> int:
    """Index or re-index one resume. Returns the number of indexed chunks."""
    resume_path = Path(path).expanduser().resolve()
    chunks = chunk_resume(resume_path)
    if not chunks:
        return 0

    collection = get_collection(persist_dir=persist_dir)

    # Remove old chunks for this source file before re-indexing it.
    source_file = chunks[0]["source_file"]
    collection.delete(where={"source_file": source_file})

    texts_to_embed = [
        f"{chunk['heading_path']}\n{chunk['content']}" for chunk in chunks
    ]
    embeddings = create_embeddings(texts_to_embed)

    collection.upsert(
        ids=[chunk["chunk_id"] for chunk in chunks],
        documents=[chunk["content"] for chunk in chunks],
        embeddings=embeddings,
        metadatas=[
            {
                "candidate_id": chunk["candidate_id"],
                "candidate_name": chunk["candidate_name"],
                "source_file": chunk["source_file"],
                "heading_path": chunk["heading_path"],
                "chunk_index": chunk["chunk_index"],
                "allowed_roles": chunk["allowed_roles"],
            }
            for chunk in chunks
        ],
    )

    return len(chunks)


def index_resume_folder(
    folder: Path | str = RESUME_DIR,
    persist_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Index every supported resume under a folder, recursively."""
    resume_folder = Path(folder).expanduser().resolve()
    if not resume_folder.is_dir():
        raise FileNotFoundError(
            f"Resume folder not found: {resume_folder}. Create it and add resumes."
        )

    indexed_files = 0
    indexed_chunks = 0
    failures: list[dict[str, str]] = []

    for path in sorted(resume_folder.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        try:
            count = index_resume_file(path, persist_dir=persist_dir)
            indexed_files += 1
            indexed_chunks += count
        except Exception as exc:
            failures.append({"file": str(path), "error": str(exc)})

    return {
        "indexed_files": indexed_files,
        "indexed_chunks": indexed_chunks,
        "failures": failures,
        "collection_name": COLLECTION_NAME,
    }


def _allowed_filter(user_role: str) -> dict[str, Any]:
    if not user_role or not user_role.strip():
        raise ValueError("user_role cannot be empty")
    return {"allowed_roles": {"$contains": user_role}}


def semantic_search(
    query: str,
    user_role: str = "hr_recruiter",
    top_k: int = 10,
    persist_dir: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve semantically similar resume chunks from this project's DB."""
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty")
    if top_k <= 0:
        raise ValueError("top_k must be greater than zero")

    collection = get_collection(persist_dir=persist_dir)
    if collection.count() == 0:
        return []

    results = collection.query(
        query_embeddings=[create_embedding(query)],
        n_results=min(top_k, collection.count()),
        where=_allowed_filter(user_role),
        include=["documents", "metadatas", "distances"],
    )

    ids = results.get("ids", [[]])[0]
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    return [
        {
            "chunk_id": ids[index],
            "content": documents[index],
            "metadata": metadatas[index],
            "distance": distances[index],
        }
        for index in range(len(ids))
    ]


def keyword_search(
    query: str,
    user_role: str = "hr_recruiter",
    top_k: int = 10,
    persist_dir: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve chunks using BM25-style keyword scoring."""
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty")
    if top_k <= 0:
        raise ValueError("top_k must be greater than zero")

    collection = get_collection(persist_dir=persist_dir)
    stored = collection.get(
        where=_allowed_filter(user_role),
        include=["documents", "metadatas"],
    )

    ids = stored.get("ids", [])
    documents = stored.get("documents", [])
    metadatas = stored.get("metadatas", [])

    if not documents:
        return []

    tokenized_docs = [
        tokenize(f"{metadata.get('heading_path', '')} {document}")
        for document, metadata in zip(documents, metadatas)
    ]
    doc_lengths = [len(tokens) for tokens in tokenized_docs]
    average_length = sum(doc_lengths) / len(doc_lengths) if doc_lengths else 0
    if average_length == 0:
        return []

    document_frequency = Counter(
        token for tokens in tokenized_docs for token in set(tokens)
    )
    query_terms = set(tokenize(query))
    total_docs = len(tokenized_docs)
    k1 = 1.5
    b = 0.75
    matches: list[dict[str, Any]] = []

    for index, tokens in enumerate(tokenized_docs):
        term_counts = Counter(tokens)
        score = 0.0

        for term in query_terms:
            frequency = term_counts[term]
            if frequency == 0:
                continue

            doc_frequency = document_frequency[term]
            inverse_frequency = math.log(
                1 + (total_docs - doc_frequency + 0.5) / (doc_frequency + 0.5)
            )
            length_factor = frequency + k1 * (
                1 - b + b * doc_lengths[index] / average_length
            )
            score += (
                inverse_frequency
                * frequency
                * (k1 + 1)
                / length_factor
            )

        if score > 0:
            matches.append(
                {
                    "chunk_id": ids[index],
                    "content": documents[index],
                    "metadata": metadatas[index],
                    "bm25_score": score,
                }
            )

    matches.sort(key=lambda item: item["bm25_score"], reverse=True)
    return matches[:top_k]


def hybrid_search(
    query: str,
    user_role: str = "hr_recruiter",
    top_k: int = 10,
    persist_dir: Path | str | None = None,
    rrf_k: int = 60,
) -> list[dict[str, Any]]:
    """Combine semantic and keyword rankings using Reciprocal Rank Fusion."""
    if top_k <= 0:
        raise ValueError("top_k must be greater than zero")

    semantic_results = semantic_search(
        query, user_role=user_role, top_k=top_k, persist_dir=persist_dir
    )
    keyword_results = keyword_search(
        query, user_role=user_role, top_k=top_k, persist_dir=persist_dir
    )

    combined: dict[str, dict[str, Any]] = {}

    for rank, result in enumerate(semantic_results, start=1):
        chunk_id = result["chunk_id"]
        combined.setdefault(
            chunk_id,
            {
                **result,
                "semantic_rank": None,
                "keyword_rank": None,
                "hybrid_score": 0.0,
            },
        )
        combined[chunk_id]["semantic_rank"] = rank
        combined[chunk_id]["hybrid_score"] += 1 / (rrf_k + rank)

    for rank, result in enumerate(keyword_results, start=1):
        chunk_id = result["chunk_id"]
        combined.setdefault(
            chunk_id,
            {
                **result,
                "semantic_rank": None,
                "keyword_rank": None,
                "hybrid_score": 0.0,
            },
        )
        combined[chunk_id]["keyword_rank"] = rank
        combined[chunk_id]["hybrid_score"] += 1 / (rrf_k + rank)

    ranked = sorted(
        combined.values(),
        key=lambda item: item["hybrid_score"],
        reverse=True,
    )
    return ranked[:top_k]


def inspect_collection(
    persist_dir: Path | str | None = None,
    sample_size: int = 10,
) -> dict[str, Any]:
    """Return basic information about the local candidate-resume collection."""
    collection = get_collection(persist_dir=persist_dir)
    sample = collection.get(
        limit=sample_size,
        include=["metadatas"],
    )
    return {
        "collection_name": collection.name,
        "persist_directory": str(Path(persist_dir) if persist_dir else CHROMA_DIR),
        "total_chunks": collection.count(),
        "sample_metadata": sample.get("metadatas", []),
    }


if __name__ == "__main__":
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)

    print("Recruitment resume RAG")
    print(f"Resume folder: {RESUME_DIR}")
    print(f"Chroma folder: {CHROMA_DIR}")

    if not any(
        path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        for path in RESUME_DIR.rglob("*")
    ):
        print("No resumes found. Add PDF, DOCX, TXT or MD resumes to data/resumes/." )
    else:
        summary = index_resume_folder()
        print(json.dumps(summary, indent=2))
        print(json.dumps(inspect_collection(), indent=2, default=str))
