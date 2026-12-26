from services.candidate_profiles import build_candidate_profiles


def test_multiple_chunks_are_grouped_into_one_candidate():

    chunks = [
        {
            "chunk_id": "candidate_001:0",
            "content": "Backend Developer with 4 years experience.",
            "metadata": {
                "candidate_id": "candidate_001",
                "candidate_name": "Candidate 001",
                "source_file": "candidate_001.txt",
                "heading_path": "Summary",
                "chunk_index": 0
            }
        },
        {
            "chunk_id": "candidate_001:1",
            "content": "Node.js and PostgreSQL experience.",
            "metadata": {
                "candidate_id": "candidate_001",
                "candidate_name": "Candidate 001",
                "source_file": "candidate_001.txt",
                "heading_path": "Skills",
                "chunk_index": 1
            }
        }
    ]

    profiles = build_candidate_profiles(chunks)

    assert len(profiles) == 1

    profile = profiles[0]

    assert profile["candidate_id"] == "candidate_001"

    assert profile["chunk_count"] == 2

    assert "Node.js" in profile["resume_text"]

    assert "PostgreSQL" in profile["resume_text"]


def test_different_candidates_are_kept_separate():

    chunks = [
        {
            "chunk_id": "candidate_001:0",
            "content": "Node.js developer",
            "metadata": {
                "candidate_id": "candidate_001",
                "candidate_name": "Candidate 001",
                "source_file": "candidate_001.txt",
                "heading_path": "Skills",
                "chunk_index": 0
            }
        },
        {
            "chunk_id": "candidate_002:0",
            "content": "Java developer",
            "metadata": {
                "candidate_id": "candidate_002",
                "candidate_name": "Candidate 002",
                "source_file": "candidate_002.txt",
                "heading_path": "Skills",
                "chunk_index": 0
            }
        }
    ]

    profiles = build_candidate_profiles(chunks)

    assert len(profiles) == 2

    candidate_ids = {
        profile["candidate_id"]
        for profile in profiles
    }

    assert candidate_ids == {
        "candidate_001",
        "candidate_002"
    }