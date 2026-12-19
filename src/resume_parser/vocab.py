"""Word lists the parsers share.

These are deliberately small and boring. A list is only worth having where a
word is *evidence* (a section called "Experience", a title containing
"Engineer"), and every list here is used as one signal among several, never as a
verdict on its own.
"""

from __future__ import annotations

import re

# --- section headings -----------------------------------------------------

SECTION_TITLES: dict[str, frozenset[str]] = {
    "summary": frozenset(
        {
            "summary", "professional summary", "career summary", "executive summary", "profile",
            "professional profile", "about", "about me", "objective", "career objective",
            "personal statement", "overview",
        }
    ),
    "experience": frozenset(
        {
            "experience", "work experience", "professional experience", "employment",
            "employment history", "work history", "career history", "relevant experience",
            "professional background", "positions held", "experience and projects",
        }
    ),
    "education": frozenset(
        {
            "education", "academic background", "academics", "education and training",
            "academic history", "educational background",
        }
    ),
    "skills": frozenset(
        {
            "skills", "technical skills", "core competencies", "competencies", "key skills",
            "technologies", "tech stack", "areas of expertise", "expertise", "tools",
            "skills and tools", "technical proficiencies", "proficiencies", "skills summary",
            "skills and technologies", "technical expertise",
        }
    ),
    "certifications": frozenset(
        {
            "certifications", "certificates", "licenses", "licenses and certifications",
            "certifications and licenses", "credentials", "professional certifications",
        }
    ),
    "projects": frozenset(
        {
            "projects", "personal projects", "selected projects", "side projects",
            "academic projects", "open source", "open source projects", "key projects",
            "notable projects",
        }
    ),
    "contact": frozenset({"contact", "contact info", "contact information", "personal details"}),
    "other": frozenset(
        {
            "languages", "awards", "honors", "honors and awards", "publications", "volunteer",
            "volunteering", "volunteer experience", "interests", "hobbies", "references",
            "activities", "leadership", "patents", "speaking", "courses", "coursework",
            "extracurricular activities", "achievements", "memberships",
        }
    ),
}  # fmt: skip

#: Words that, inside a short line, point at a section kind without being the
#: whole title ("Relevant Experience", "Core Technical Skills").
SECTION_WORDS: dict[str, frozenset[str]] = {
    "summary": frozenset({"summary", "profile", "objective"}),
    "experience": frozenset({"experience", "employment"}),
    "education": frozenset({"education", "academic", "academics"}),
    "skills": frozenset({"skills", "competencies", "technologies", "expertise", "proficiencies"}),
    "certifications": frozenset({"certifications", "certificates", "licenses", "credentials"}),
    "projects": frozenset({"projects"}),
    "other": frozenset(
        {"awards", "honors", "publications", "volunteer", "volunteering", "interests", "hobbies",
         "references", "activities", "leadership", "languages", "patents", "coursework"}
    ),
}  # fmt: skip

# --- job titles and employers --------------------------------------------

TITLE_WORDS = frozenset(
    [
        "engineer",
        "developer",
        "programmer",
        "architect",
        "analyst",
        "scientist",
        "researcher",
        "designer",
        "consultant",
        "manager",
        "director",
        "lead",
        "head",
        "chief",
        "officer",
        "president",
        "founder",
        "cofounder",
        "co-founder",
        "owner",
        "intern",
        "trainee",
        "apprentice",
        "associate",
        "assistant",
        "coordinator",
        "specialist",
        "administrator",
        "technician",
        "tester",
        "qa",
        "sre",
        "devops",
        "supervisor",
        "executive",
        "strategist",
        "writer",
        "editor",
        "producer",
        "accountant",
        "auditor",
        "teacher",
        "instructor",
        "professor",
        "lecturer",
        "tutor",
        "nurse",
        "physician",
        "therapist",
        "representative",
        "recruiter",
        "clerk",
        "cashier",
        "advisor",
        "adviser",
        "planner",
        "buyer",
        "controller",
        "generalist",
        "agent",
        "paralegal",
        "attorney",
        "counsel",
        "partner",
        "principal",
        "fellow",
    ]
)
TITLE_MODIFIERS = frozenset(
    [
        "senior",
        "sr",
        "junior",
        "jr",
        "staff",
        "principal",
        "lead",
        "associate",
        "chief",
        "vice",
        "vp",
        "deputy",
        "assistant",
    ]
)
COMPANY_WORDS = frozenset(
    [
        "inc",
        "incorporated",
        "llc",
        "ltd",
        "limited",
        "corp",
        "corporation",
        "co",
        "company",
        "gmbh",
        "plc",
        "ag",
        "sa",
        "pty",
        "technologies",
        "technology",
        "systems",
        "solutions",
        "labs",
        "lab",
        "group",
        "partners",
        "holdings",
        "software",
        "consulting",
        "services",
        "bank",
        "industries",
        "enterprises",
        "foundation",
        "agency",
        "capital",
        "ventures",
        "health",
        "healthcare",
        "hospital",
        "studio",
        "studios",
        "networks",
        "analytics",
        "media",
        "works",
        "financial",
        "insurance",
        "logistics",
        "robotics",
    ]
)
INSTITUTION_WORDS = frozenset(
    ["university", "college", "institute", "school", "academy", "polytechnic", "universität", "universidad"]
)

# --- locations -------------------------------------------------------------

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}  # fmt: skip
CA_PROVINCES = frozenset(["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"])
COUNTRIES = frozenset(
    [
        "United States",
        "USA",
        "US",
        "Canada",
        "United Kingdom",
        "UK",
        "England",
        "Scotland",
        "Ireland",
        "Germany",
        "France",
        "Spain\n    ",
        "Italy",
        "Netherlands",
        "Sweden",
        "Norway",
        "Denmark",
        "Finland",
        "Poland",
        "Portugal",
        "Switzerland",
        "Austria",
        "Belgium\n    ",
        "India",
        "Singapore",
        "Australia",
        "New Zealand",
        "Japan",
        "China",
        "South Korea",
        "Brazil",
        "Mexico",
        "Israel\n    ",
        "United Arab Emirates",
        "UAE",
        "South Africa",
        "Nigeria",
        "Kenya",
        "Egypt",
        "Philippines",
        "Vietnam",
        "Indonesia\n    ",
        "Argentina",
        "Chile",
        "Colombia",
    ]
)

_CITY = r"[A-Z][A-Za-z.'’\u00c0-\u024f-]+(?: (?:[A-Z][A-Za-z.'’\u00c0-\u024f-]+|de|la|of|do|da)){0,3}"
_STATE_NAMES = "|".join(sorted((re.escape(n) for n in US_STATES.values()), key=len, reverse=True))
_REGION = (
    rf"(?:{_STATE_NAMES}|{'|'.join(sorted(US_STATES))}|{'|'.join(sorted(CA_PROVINCES))}"
    rf"|{'|'.join(re.escape(c) for c in sorted(COUNTRIES, key=len, reverse=True))})"
)
LOCATION = re.compile(
    rf"(?<![\w@.])(?P<place>(?P<city>{_CITY}),\s*(?P<region>{_REGION})"
    rf"(?:,\s*(?P<country>{_REGION}))?(?:\s+\d{{5}}(?:-\d{{4}})?)?)(?![\w@])"
)
REMOTE = re.compile(r"(?<![\w@])(?:fully\s+)?remote(?:\s*\((?:us|usa|worldwide|global)\))?(?![\w@])", re.I)

# --- education and certifications -------------------------------------------

_SUBJECTS = (
    r"(?:Science|Arts|Engineering|Technology|Business(?:\s+Administration)?|Fine\s+Arts|Education"
    r"|Architecture|Laws|Applied\s+Science|Computer\s+Science|Information\s+Technology)"
)
DEGREE = re.compile(
    rf"""(?<![\w])(?:
        (?:bachelor|master|doctor)(?:'s|’s)?(?:\s+of\s+{_SUBJECTS})?
      | associate(?:'s|’s)?(?:\s+degree|\s+of\s+{_SUBJECTS})
      | ph\.?\s?d\.?
      | m\.?\s?b\.?\s?a\.?
      | b\.?\s?(?:sc|s|a|e|eng|tech)\.?(?![A-Za-z])
      | m\.?\s?(?:sc|s|a|eng|tech)\.?(?![A-Za-z])
      | diploma
    )""",
    re.I | re.X,
)
ISSUERS = (
    "Amazon Web Services", "AWS", "Google Cloud", "Google", "Microsoft", "Oracle", "Cisco",
    "CompTIA", "PMI", "ISC2", "(ISC)²", "Scrum Alliance", "Scrum.org", "Salesforce", "HashiCorp",
    "Red Hat", "Coursera", "Udacity", "edX", "Linux Foundation", "Databricks", "Snowflake",
    "Kubernetes", "CNCF", "ISACA", "Project Management Institute",
)  # fmt: skip


def heading_kind(title: str) -> tuple[str, str] | None:
    """Classify a candidate heading by its wording.

    Returns ``(kind, strength)`` with strength ``exact`` (the whole line is a
    known title) or ``partial`` (a known word inside a short line), or ``None``.
    A partial match that names two kinds, or the word "volunteer" next to
    "experience", resolves to ``other``: mixing unpaid or unrelated work into
    employment is worse than leaving the section unparsed.
    """
    normal = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9&+/ ]+", " ", title.lower())).strip()
    normal = normal.replace("&", "and").replace(" / ", " and ")
    for kind, titles in SECTION_TITLES.items():
        if normal in titles:
            return kind, "exact"
    words = set(re.findall(r"[a-z]+", normal))
    if words & COMPANY_WORDS:
        return None  # "Fernhill Technologies" is an employer, not a skills heading
    kinds = {kind for kind, vocab in SECTION_WORDS.items() if words & vocab}
    if len(kinds) == 1:
        return next(iter(kinds)), "partial"
    if kinds:
        return "other", "partial"
    return None
