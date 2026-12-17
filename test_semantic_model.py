
import torch
from sentence_transformers import SentenceTransformer, util

# Select GPU if CUDA is available; otherwise use CPU
device = "cuda" if torch.cuda.is_available() else "cpu"

print("Selected device:", device)

# Load the pretrained semantic model
print("Loading AI model...")
model = SentenceTransformer("all-MiniLM-L6-v2", device=device)

# Example resume skills and job requirements
resume_skills = [
    "Python programming",
    "SQL database management",
    "Machine learning"
]

job_skills = [
    "Python",
    "Database management",
    "Deep learning",
    "Java programming"
]

# Convert skills into numerical embeddings
resume_embeddings = model.encode(resume_skills, convert_to_tensor=True)
job_embeddings = model.encode(job_skills, convert_to_tensor=True)

# Calculate similarity scores
similarities = util.cos_sim(job_embeddings, resume_embeddings)

print("\nSkill Similarity Results:")

for i, job_skill in enumerate(job_skills):
    best_match_index = similarities[i].argmax().item()
    score = similarities[i][best_match_index].item()

    print(
        f"{job_skill} -> {resume_skills[best_match_index]} "
        f"(Similarity: {score:.2f})"
    )

print("\nModel test completed successfully!")