import re

# Canonical terms shared by resume matching, ATS checks and background discovery.
# Multi-word and punctuation-heavy terms are explicit to reduce false matches.
SKILL_TERMS = (
    "active directory", "incident response", "threat hunting", "threat intelligence",
    "vulnerability assessment", "penetration testing", "network security",
    "information security", "application security", "cloud security",
    "burp suite", "metasploit", "wireshark", "nmap", "nessus", "splunk",
    "microsoft sentinel", "elastic stack", "kibana", "siem", "soc",
    "tcp/ip", "dns", "dhcp", "firewall", "networking", "linux", "windows",
    "kubernetes", "docker", "terraform", "amazon web services", "aws",
    "microsoft azure", "azure", "google cloud", "gcp",
    "machine learning", "deep learning", "natural language processing", "nlp",
    "computer vision", "scikit-learn", "tensorflow", "pytorch", "pandas", "numpy",
    "data analysis", "power bi", "tableau", "excel",
    "javascript", "typescript", "node.js", "react", "next.js", "angular", "vue",
    "express.js", "fastapi", "django", "flask", "spring boot",
    "postgresql", "mysql", "mongodb", "redis", "sqlite", "sql", "rest api",
    "html", "css", "tailwind css", "git", "github", "python", "java",
    "c++", "c#", "php", "go", "rust", "ruby",
    "owasp", "cryptography", "encryption", "ethical hacking", "cybersecurity",
    "cyber security", "problem solving", "communication", "teamwork",
)


def _contains_term(source: str, term: str) -> bool:
    # Whole-token boundaries prevent Java matching inside JavaScript.
    pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
    return re.search(pattern, source, flags=re.IGNORECASE) is not None


def extract_skills(text: str, limit: int = 60) -> list[str]:
    """Extract known skills from comma-separated profile fields or resume prose."""
    source = re.sub(r"\s+", " ", str(text or "")).strip().lower()
    if not source:
        return []
    found = [term for term in SKILL_TERMS if _contains_term(source, term)]
    return found[:max(0, min(limit, 100))]
