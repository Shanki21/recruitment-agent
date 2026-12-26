"""Generate 100 clearly fictional resumes for local demonstration/testing."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESUME_DIR = ROOT / "data" / "resumes"

SKILL_PROFILES = [
    ["Node.js", "JavaScript", "TypeScript", "SQL", "PostgreSQL", "REST APIs", "AWS", "Docker", "Redis"],
    ["Java", "Spring Boot", "Core Java", "SQL", "PostgreSQL", "REST APIs", "Docker", "AWS"],
    ["Node.js", "Express.js", "JavaScript", "MongoDB", "REST APIs", "Redis"],
    ["Python", "Django", "PostgreSQL", "REST APIs", "Docker", "AWS"],
    ["Node.js", "JavaScript", "MySQL", "REST APIs", "AWS"],
    ["Node.js", "TypeScript", "SQL", "REST APIs", "Docker", "Redis"],
    ["React", "JavaScript", "TypeScript", "Node.js", "REST APIs", "MongoDB"],
    ["Python", "FastAPI", "SQL", "PostgreSQL", "Docker", "Kafka"],
]

RESPONSIBILITIES = [
    "Developed scalable backend services.",
    "Designed and maintained REST APIs.",
    "Optimized database queries and application performance.",
    "Implemented authentication and authorization.",
    "Implemented caching using Redis.",
    "Deployed applications using cloud infrastructure.",
]


def generate_resume(number: int) -> str:
    skills = SKILL_PROFILES[number % len(SKILL_PROFILES)]
    years = 1 + (number * 7) % 8
    selected_responsibilities = RESPONSIBILITIES[:2 + number % len(RESPONSIBILITIES)]
    return f"""Name: Synthetic Candidate {number:03d}

# Professional Summary
Backend / Software Developer with {years} years of professional experience building and maintaining applications.

# Technical Skills
{chr(10).join('- ' + skill for skill in skills)}

# Professional Experience
Software Engineer | Sample Technology Company
2020 - Present

{chr(10).join('- ' + item for item in selected_responsibilities)}

# Projects
Built sample services involving API development, database management, authentication, caching and deployment.

# Education
Bachelor of Technology in Computer Science.

# Notice
This is fictional synthetic data created only for software testing and demonstration. It does not represent a real person.
""".strip()


def main() -> None:
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    generated = 0
    skipped = 0
    for number in range(1, 101):
        path = RESUME_DIR / f"candidate_{number:03d}.txt"
        if path.exists():
            skipped += 1
            continue
        path.write_text(generate_resume(number), encoding="utf-8")
        generated += 1
    print(f"Generated: {generated}; skipped existing: {skipped}; total files: {len(list(RESUME_DIR.glob('candidate_*.txt')))}")


if __name__ == "__main__":
    main()
