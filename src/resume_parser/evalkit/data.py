"""Invented raw material for the corpus: no real person, employer or school."""

from __future__ import annotations

FIRST_NAMES = (
    "Avery", "Jordan", "Priya", "Mateo", "Hana", "Tobias", "Imani", "Leon", "Sofia", "Kofi",
    "Marta", "Dev", "Nora", "Ellis", "Yuki", "Ravi", "Clara", "Omar", "Ingrid", "Felix",
    "Amara", "Theo", "Lucia", "Idris", "Mina", "Gus", "Rhea", "Caleb", "Noor", "Pablo",
)  # fmt: skip
LAST_NAMES = (
    "Whitlock", "Okafor", "Brennan", "Castellano", "Lindqvist", "Nakamura", "Abernathy", "Delacroix",
    "Mukherjee", "Halvorsen", "Pemberton", "Ikeda", "Vasquez", "Thornbury", "Adeyemi", "Kowalczyk",
    "Fairweather", "Santoro", "Bergstrom", "Ramanathan", "Oyelaran", "Hargrove", "Moretti", "Quigley",
)  # fmt: skip

COMPANIES = (
    "Brightwave Software", "Harbor Analytics", "Pinecrest Systems", "Lumen Robotics", "Cobalt Health",
    "Redwood Logistics", "Quartz Financial", "Ironbridge Capital", "Maple Street Studio",
    "Tidewater Networks", "Summit Ridge Consulting", "Larkspur Labs", "Northgate Group",
    "Fernhill Technologies", "Copperline Media", "Stonebridge Insurance", "Kestrel", "Foxglove",
    "Bluefin", "Orchard Row", "Halcyon", "Meridian Works", "Saltmarsh Partners", "Crestview Bank",
    "Ember Cloud Services", "Wrenfield Holdings", "Alder & Finch", "Vantage Point Solutions",
)  # fmt: skip
TITLES = (
    "Software Engineer", "Senior Software Engineer", "Backend Developer", "Data Analyst",
    "Senior Data Engineer", "DevOps Engineer", "Machine Learning Engineer", "Engineering Manager",
    "QA Engineer", "Technical Lead", "Staff Software Engineer", "Business Analyst", "UX Designer",
    "Systems Administrator", "Product Manager", "Financial Analyst", "Account Manager",
    "Marketing Coordinator", "Data Scientist", "Solutions Architect", "Project Manager",
    "Site Reliability Engineer", "Frontend Developer", "Research Assistant",
)  # fmt: skip
INTERN_TITLES = ("Software Engineering Intern", "Data Science Intern", "Analyst Intern")

CITIES = (
    ("Austin", "TX"), ("Denver", "CO"), ("Raleigh", "NC"), ("Portland", "OR"), ("Columbus", "OH"),
    ("Madison", "WI"), ("Boise", "ID"), ("Pittsburgh", "PA"), ("Tampa", "FL"), ("Salt Lake City", "UT"),
    ("Minneapolis", "MN"), ("Nashville", "TN"), ("Richmond", "VA"), ("Albany", "NY"), ("Tucson", "AZ"),
)  # fmt: skip
INTL_CITIES = (
    ("Toronto", "Canada"),
    ("Pune", "India"),
    ("Dublin", "Ireland"),
    ("Lisbon", "Portugal"),
)

SCHOOLS = (
    "Springfield State University", "Lakeview College", "Riverside Institute of Technology",
    "Northfield University", "Cedar Valley College", "Ashford University", "Westbrook Polytechnic",
    "Granite Peak University", "Harlow College", "Eastmoor Institute",
)  # fmt: skip
DEGREES = (
    ("B.S.", "Computer Science"), ("B.S.", "Information Systems"), ("B.A.", "Economics"),
    ("M.S.", "Data Science"), ("M.S.", "Computer Engineering"), ("Bachelor of Science", "Mathematics"),
    ("MBA", None), ("Ph.D.", "Statistics"), ("B.Tech", "Electronics"), ("Master of Science", "Statistics"),
)  # fmt: skip

CERTS = (
    ("AWS Certified Solutions Architect", "Amazon Web Services"),
    ("Certified Kubernetes Administrator", "Linux Foundation"),
    ("Professional Scrum Master I", "Scrum.org"),
    ("Google Data Analytics Certificate", "Coursera"),
    ("Azure Fundamentals", "Microsoft"),
    ("Terraform Associate", "HashiCorp"),
    ("Data Engineering Foundations", "Northfield Institute"),
    ("Applied Statistics Credential", "Harlow College"),
)  # fmt: skip

#: Taxonomy skills that are safe to mention in prose (never ambiguous).
SAFE_SKILLS = (
    "Python", "Java", "TypeScript", "JavaScript", "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis",
    "Docker", "Kubernetes", "Terraform", "AWS", "Azure", "GCP", "Kafka", "Spark", "Airflow",
    "Django", "Flask", "FastAPI", "React", "Node.js", "TensorFlow", "PyTorch", "Pandas", "Git",
    "Jenkins", "Linux", "GraphQL", "Tableau", "Snowflake", "Ansible", "Elasticsearch", "Scala",
)  # fmt: skip
#: Skills whose names are ordinary words or letters; only ever listed in skills sections.
AMBIGUOUS_SKILLS = ("Go", "R", "C", "Swift", "Excel", "Agile")
#: Things a skills list holds that a small taxonomy does not know.
UNKNOWN_SKILLS = (
    "Kubeflow", "Great Expectations", "Prefect", "Metabase", "Datadog", "Terragrunt", "Dagster",
    "Feast", "Trino", "Pulumi", "Bazel",
)  # fmt: skip

OBJECTS = (
    "an ingestion service", "a billing pipeline", "an internal reporting tool", "a search index",
    "a notification system", "the checkout flow", "a feature store", "an access-control layer",
    "a scheduling service", "the onboarding workflow", "an audit trail", "a forecasting model",
)  # fmt: skip
UNITS = ("requests", "records", "events", "orders", "reports", "messages")
OUTCOMES = (
    "cut processing time by {n} percent", "reduced incidents by {n} percent",
    "supported {n} thousand daily users", "saved the team {n} hours a week",
    "raised test coverage from {a} to {n} percent",
)  # fmt: skip
#: Templates with tech slots. ``{t1}``/``{t2}`` are filled with skills from the person's own pool.
TECH_BULLETS = (
    "Built {obj} in {t1} and {t2} that handled {n} million {unit} a day",
    "Migrated {obj} from {t1} to {t2}, which {outcome}",
    "Designed and shipped {obj} using {t1}; {outcome}",
    "Automated deployments for {obj} with {t1}, which {outcome}",
    "Owned the on-call rotation for {obj} running on {t1} and {t2}",
    "Wrote end-to-end tests and dashboards for {obj}, and {outcome}",
)  # fmt: skip
#: Templates with no skill in them, including decoys that look like skills to a naive matcher.
PLAIN_BULLETS = (
    "Led go-to-market planning for {n} regional launches and {outcome}",
    "Prepared Series C diligence materials two weeks ahead of schedule",
    "Mentored {n} junior engineers through their first production releases",
    "Excel at cross-team communication was called out in three performance reviews",
    "Partnered with product and design to turn customer interviews into a roadmap, and {outcome}",
    "Documented the release process, which {outcome}",
    "Ran weekly planning with stakeholders in four time zones and {outcome}",
    "Interviewed over {n} candidates and wrote the rubric the team still uses",
)  # fmt: skip
SUMMARY_PARTS = (
    "Engineer with {y} years of experience building reliable data and platform services.",
    "Focused on clear interfaces, careful testing and small, reviewable changes.",
    "Comfortable owning a system from design through on-call.",
    "Enjoys working with analysts and product managers to turn vague requests into measurable work.",
)  # fmt: skip
PROJECT_NAMES = (
    "Open-source log viewer", "Trail conditions tracker", "Recipe scaling calculator",
    "Neighborhood bus arrival board", "Budget planner", "Chess opening trainer",
)  # fmt: skip
PROJECT_LINES = (
    "Command-line tool that parses structured logs and highlights slow requests",
    "Small web app that merges public trail reports into one daily view",
    "Rewrote the scheduler so the arrival board refreshes in under two seconds",
)  # fmt: skip
