import re

SKILLS_DB = [
    "python", "django", "flask", "javascript", "typescript",
    "html", "css", "react", "angular", "vue", "node.js",
    "sql", "mysql", "postgresql", "mongodb", "java", "c++",
    "c#", ".net", "aws", "azure", "docker", "kubernetes",
    "git", "github", "machine learning", "data analysis",
    "excel", "power bi", "tableau", "rest api", "api",
    "linux", "pandas", "numpy", "scikit-learn", "figma"
]

ACTION_VERBS = [
    "developed", "managed", "created", "built", "led",
    "improved", "designed", "implemented", "automated",
    "delivered", "optimized", "analyzed"
]

SECTION_PATTERNS = {
    "Contact Information": r"\b(email|phone|contact|linkedin|github)\b",
    "Professional Summary": r"\b(summary|objective|profile)\b",
    "Skills": r"\b(technical skills|skills|technologies)\b",
    "Experience": r"\b(experience|employment|work history|internship)\b",
    "Education": r"\b(education|academic|qualification)\b",
    "Projects": r"\b(projects|personal projects|academic projects)\b",
    "Certifications": r"\b(certifications|certificates|courses)\b"
}

def analyze_resume(resume_text, job_desc=""):
    resume = re.sub(r"\s+", " ", resume_text.lower())
    job = re.sub(r"\s+", " ", job_desc.lower())

    found = [skill for skill in SKILLS_DB if re.search(
        r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])", resume
    )]

    required = [skill for skill in SKILLS_DB if re.search(
        r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])", job
    )]
    missing = [skill for skill in required if skill not in found]

    words = len(resume.split())
    sections = [
        name for name, pattern in SECTION_PATTERNS.items()
        if re.search(pattern, resume)
    ]
    email_found = bool(re.search(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", resume, re.I))
    phone_found = bool(re.search(r"(?:\+?\d[\d\s().-]{8,}\d)", resume))
    action_count = sum(1 for verb in ACTION_VERBS if re.search(r"\b" + verb + r"\b", resume))

    score = 0
    score += min(len(found) * 3, 30)
    score += min(len(sections) * 5, 30)
    score += 10 if 250 <= words <= 800 else 5 if 150 <= words < 250 or 800 < words <= 1000 else 0
    score += 5 if email_found else 0
    score += 5 if phone_found else 0
    score += min(action_count * 2, 10)
    score += min(max(0, 10 - len(missing) * 2), 10) if job else 10

    tips = []
    if not email_found:
        tips.append("Add a professional email address.")
    if not phone_found:
        tips.append("Add a reachable phone number.")
    for section in ["Skills", "Education", "Projects"]:
        if section not in sections:
            tips.append(f"Add a clearly labelled {section} section.")
    if words < 250:
        tips.append("Add relevant project, education and experience details.")
    elif words > 1000:
        tips.append("Keep the resume concise and prioritize relevant information.")
    if missing:
        tips.append("Consider adding these job-description skills only if you genuinely have them: " + ", ".join(missing[:8]))
    if action_count < 3:
        tips.append("Use specific action verbs to describe your work and achievements.")
    if not tips:
        tips.append("Keep your resume tailored to each job description.")

    score = min(score, 100)
    return {
        "score": score,
        "grade": "Excellent" if score >= 80 else "Good" if score >= 60 else "Needs Improvement",
        "skills_found": found,
        "missing_skills": missing,
        "word_count": words,
        "sections_found": sections,
        "tips": tips
    }
