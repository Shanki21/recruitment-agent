import re
from collections import defaultdict
from typing import Any

from services import resume_rag


def extract_candidate_name(
    resume_text: str,
    metadata_name: str | None = None
) -> str:

    if metadata_name and metadata_name.strip().lower() != "unknown":
        return metadata_name.strip()

    match = re.search(
        r"(?im)^\s*(?:candidate\s+)?name\s*:\s*(.+?)\s*$",
        resume_text
    )

    if match:
        return match.group(1).strip()

    return "Unknown"

def build_candidate_profiles(
    chunks: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """
    Combine multiple resume chunks into one candidate profile.
    """

    grouped = defaultdict(list)

    for chunk in chunks:

        metadata = chunk.get("metadata", {})
        candidate_id = metadata.get("candidate_id")

        if not candidate_id:
            continue

        grouped[candidate_id].append(chunk)

    profiles = []

    for candidate_id, candidate_chunks in grouped.items():

        # Keep resume chunks in a consistent order.
        candidate_chunks.sort(
            key=lambda item: (
                item.get("metadata", {}).get("source_file", ""),
                item.get("metadata", {}).get("chunk_index", 0)
            )
        )

        first_metadata = candidate_chunks[0].get(
            "metadata", {}
        )

        sections = []
        source_files = set()

        for chunk in candidate_chunks:

            metadata = chunk.get("metadata", {})

            heading = metadata.get(
                "heading_path", "Overview"
            )

            content = chunk.get("content", "")

            source_file = metadata.get("source_file")

            if source_file:
                source_files.add(source_file)

            sections.append(
                f"SECTION: {heading}\n{content}"
            )

        profiles.append({
            "candidate_id": candidate_id,

            "candidate_name": extract_candidate_name(
                "\n".join(sections),
                first_metadata.get("candidate_name")
            ),

            "source_files": sorted(source_files),

            "chunk_count": len(candidate_chunks),

            "resume_text": "\n\n".join(sections),

            "evidence_chunks": candidate_chunks
        })

    return profiles


def get_all_candidate_profiles(
    user_role: str = "hr_recruiter"
) -> list[dict[str, Any]]:
    """
    Load all candidate profiles accessible to the recruiter
    from the independent recruitment ChromaDB.
    """

    collection = resume_rag.get_collection()

    if collection.count() == 0:
        return []

    stored = collection.get(
        where={
            "allowed_roles": {
                "$contains": user_role
            }
        },
        include=["documents", "metadatas"]
    )

    documents = stored.get("documents") or []
    metadatas = stored.get("metadatas") or []
    ids = stored.get("ids") or []

    chunks = []

    for index, document in enumerate(documents):

        chunks.append({
            "chunk_id": ids[index],

            "content": document,

            "metadata": metadatas[index]
        })

    return build_candidate_profiles(chunks)


def search_candidate_profiles(
    query: str,
    top_k: int = 50,
    user_role: str = "hr_recruiter"
) -> list[dict[str, Any]]:
    """
    Search candidates through hybrid RAG retrieval,
    then group matching chunks by candidate.
    """

    results = resume_rag.hybrid_search(
        query=query,
        user_role=user_role,
        top_k=top_k
    )

    profiles = build_candidate_profiles(results)

    # Preserve the strongest chunk retrieval score per candidate.
    candidate_scores = {}

    for result in results:

        candidate_id = result["metadata"]["candidate_id"]

        candidate_scores[candidate_id] = max(
            candidate_scores.get(candidate_id, 0),
            result["hybrid_score"]
        )

    for profile in profiles:
        profile["retrieval_score"] = candidate_scores.get(
            profile["candidate_id"], 0
        )

    profiles.sort(
        key=lambda profile: profile["retrieval_score"],
        reverse=True
    )

    return profiles


if __name__ == "__main__":

    print("\n========== CANDIDATE PROFILES ==========")

    profiles = get_all_candidate_profiles()

    print("Total candidates:", len(profiles))

    for profile in profiles:

        print("\nCandidate ID:", profile["candidate_id"])
        print("Candidate Name:", profile["candidate_name"])
        print("Resume Files:", profile["source_files"])
        print("Total Chunks:", profile["chunk_count"])

        print("\nResume Preview:")
        print(profile["resume_text"][:500])
