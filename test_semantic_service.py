
from services.semantic_matching_service import semantic_service

print("Model status:")
print(semantic_service.get_status())

resume_skills = [
    "Python programming",
    "SQL database management",
    "Machine learning",
    "React development"
]

test_skills = [
    "Python",
    "Database management",
    "Deep learning",
    "Frontend development",
    "Java programming"
]

print("\nSemantic Matching Results:")

for skill in test_skills:
    match, score = semantic_service.find_best_match(
        skill,
        resume_skills
    )

    print(f"{skill} -> {match} (Score: {score:.4f})")

print("\nSemantic service test completed!")
