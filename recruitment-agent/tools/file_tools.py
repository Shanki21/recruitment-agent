"""Safe local file-system tools scoped to the recruitment resume directory."""
from pathlib import Path
from typing import Any

from services.resume_rag import RESUME_DIR, SUPPORTED_EXTENSIONS


def list_resume_files() -> list[dict[str, Any]]:
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    return [
        {"name": path.name, "relative_path": path.relative_to(RESUME_DIR).as_posix(), "size_bytes": path.stat().st_size}
        for path in sorted(RESUME_DIR.rglob("*"))
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]


def _safe_resume_path(relative_path: str) -> Path:
    root = RESUME_DIR.resolve()
    candidate = (root / relative_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("Path must remain inside data/resumes.")
    if not candidate.is_file():
        raise FileNotFoundError(relative_path)
    return candidate


def read_resume_file(relative_path: str) -> str:
    path = _safe_resume_path(relative_path)
    if path.suffix.lower() not in {".txt", ".md"}:
        from services.resume_rag import load_document
        return load_document(path)
    return path.read_text(encoding="utf-8")


def search_resume_files(query: str, limit: int = 20) -> list[dict[str, str]]:
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")
    terms = [part.lower() for part in query.split() if part.strip()]
    matches = []
    for item in list_resume_files():
        try:
            content = read_resume_file(item["relative_path"])
        except Exception:
            continue
        lowered = content.lower()
        hits = sum(1 for term in terms if term in lowered)
        if hits:
            matches.append({
                "candidate_file": item["relative_path"],
                "matched_terms": str(hits),
                "preview": content[:300].replace("\n", " "),
            })
    matches.sort(key=lambda item: int(item["matched_terms"]), reverse=True)
    return matches[:limit]
