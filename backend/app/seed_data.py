import uuid

from sqlalchemy.orm import Session

from app.models import Badge, Problem, Tag

TAG_NAMES = [
    "Quran",
    "Tafsir",
    "Fiqh",
    "Seerah",
    "Tajweed",
    "Aqeedah",
    "Hadith",
    "Arabic",
    "Logic",
    "Evidence-Based",
]

BADGES = [
    ("tafsir_thinker", "Tafsir Thinker", "Solve 50 Tafsir problems."),
    ("hafiz_mode", "Hafiz Mode", "Solve 100 Quran problems."),
    ("streak_30", "30-Day Streak", "Maintain a 30-day solve streak."),
    ("hard_solver_25", "Hard Problem Solver", "Solve 25 hard problems."),
]


SAMPLE_PROBLEMS = [
    {
        "slug": "basmala-opening",
        "title": "Complete the Basmala",
        "difficulty": "easy",
        "tags": ["Quran", "Arabic"],
        "description_markdown": "Write the full basmala in simple transliteration.",
        "constraints_markdown": "Use lowercase transliteration. Spaces are allowed.",
        "input_format": "Single line text",
        "output_format": "Exact phrase",
        "validation_type": "exact",
        "validator_config": {
            "accepted_answers": [
                "bismillah ir rahman ir rahim",
                "bismillahir rahmanir rahim",
            ],
            "strip_punctuation": True,
        },
        "editorial_markdown": "This is a baseline exact-match problem to confirm the submission flow is working end-to-end.",
    },
    {
        "slug": "sabr-ayah-match",
        "title": "Find the Patience Ayah",
        "difficulty": "easy",
        "tags": ["Quran", "Evidence-Based"],
        "description_markdown": "Provide one ayah fragment that indicates patience is rewarded.",
        "constraints_markdown": "Use transliteration in lowercase.",
        "input_format": "Single line text",
        "output_format": "Exact phrase",
        "validation_type": "multi_answer",
        "validator_config": {
            "accepted_answers": [
                "inna allaha ma assabirin",
                "wallahu yuhibbus sabirin"
            ],
            "strip_punctuation": True,
        },
        "editorial_markdown": "Patience appears repeatedly in Quranic ethics. Accepted answers include common fragments used in tafsir references.",
    },
    {
        "slug": "wudu-order",
        "title": "Wudu Sequence Reconstruction",
        "difficulty": "medium",
        "tags": ["Fiqh", "Logic"],
        "description_markdown": "Reconstruct the standard sequence of wudu actions.",
        "constraints_markdown": "Use comma-separated steps.",
        "input_format": "Comma-separated list",
        "output_format": "Ordered sequence",
        "validation_type": "ordered_sequence",
        "validator_config": {
            "canonical_sequence": [
                "niyyah",
                "wash face",
                "wash arms",
                "wipe head",
                "wash feet"
            ],
            "delimiter": ",",
            "strip_punctuation": True,
        },
        "editorial_markdown": "This problem tests ordered ritual reasoning. The expected order follows the mainstream teaching sequence.",
    },
    {
        "slug": "tajweed-rule-idgham",
        "title": "Identify Idgham Context",
        "difficulty": "hard",
        "tags": ["Tajweed", "Arabic"],
        "description_markdown": "State the tajweed rule when noon sakin meets ya.",
        "constraints_markdown": "Provide rule name only.",
        "input_format": "Short text",
        "output_format": "Exact rule name",
        "validation_type": "exact",
        "validator_config": {
            "accepted_answers": [
                "idgham",
                "idgham with ghunnah"
            ],
            "strip_punctuation": True,
        },
        "editorial_markdown": "Noon sakin/tanween before ya belongs to idgham with ghunnah in standard tajweed classification.",
    },
]


def _generate_extra_problems(existing_count: int) -> list[dict]:
    generated: list[dict] = []
    difficulties = ["easy", "medium", "hard"]

    for i in range(existing_count + 1, 101):
        difficulty = difficulties[(i - 1) % 3]
        primary_tag = TAG_NAMES[(i - 1) % len(TAG_NAMES)]
        secondary_tag = TAG_NAMES[(i + 3) % len(TAG_NAMES)]
        generated.append(
            {
                "slug": f"mvp-problem-{i}",
                "title": f"MVP Structured Problem {i}",
                "difficulty": difficulty,
                "tags": [primary_tag, secondary_tag],
                "description_markdown": f"Solve structured reasoning problem {i} by producing the expected normalized answer.",
                "constraints_markdown": "No MCQ. Provide a direct textual response.",
                "input_format": "Single line text",
                "output_format": "Exact text",
                "validation_type": "exact",
                "validator_config": {
                    "accepted_answers": [f"solution {i}"],
                    "strip_punctuation": True,
                },
                "editorial_markdown": f"Problem {i} editorial: normalize input and match expected reasoning output.",
            }
        )

    return generated


def seed_database(db: Session) -> None:
    if db.query(Tag).count() == 0:
        for tag_name in TAG_NAMES:
            db.add(Tag(name=tag_name))

    if db.query(Badge).count() == 0:
        for code, name, description in BADGES:
            db.add(Badge(code=code, name=name, description=description))

    db.commit()

    tags = {tag.name: tag for tag in db.query(Tag).all()}

    # Always upsert explicit sample problems so new curated questions backfill into existing DBs.
    for item in SAMPLE_PROBLEMS:
        existing = db.query(Problem).filter(Problem.slug == item["slug"]).first()
        if existing:
            continue

        problem = Problem(
            id=str(uuid.uuid4()),
            slug=item["slug"],
            title=item["title"],
            difficulty=item["difficulty"],
            description_markdown=item["description_markdown"],
            constraints_markdown=item["constraints_markdown"],
            input_format=item["input_format"],
            output_format=item["output_format"],
            validation_type=item["validation_type"],
            validator_config=item["validator_config"],
            editorial_markdown=item["editorial_markdown"],
            review_status="published",
            is_published=True,
        )
        for tag_name in item["tags"]:
            problem.tags.append(tags[tag_name])
        db.add(problem)

    db.commit()

    if db.query(Problem).count() > len(SAMPLE_PROBLEMS):
        return

    problems = _generate_extra_problems(len(SAMPLE_PROBLEMS))

    for item in problems:
        problem = Problem(
            id=str(uuid.uuid4()),
            slug=item["slug"],
            title=item["title"],
            difficulty=item["difficulty"],
            description_markdown=item["description_markdown"],
            constraints_markdown=item["constraints_markdown"],
            input_format=item["input_format"],
            output_format=item["output_format"],
            validation_type=item["validation_type"],
            validator_config=item["validator_config"],
            editorial_markdown=item["editorial_markdown"],
            review_status="published",
            is_published=True,
        )
        for tag_name in item["tags"]:
            problem.tags.append(tags[tag_name])
        db.add(problem)

    db.commit()
