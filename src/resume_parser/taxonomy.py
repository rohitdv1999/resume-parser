"""A small built-in skill taxonomy: canonical name, aliases, and ambiguity.

Small on purpose. The point is not coverage; it is that every entry is matched
*safely*. A skill is ``ambiguous`` when its name is also ordinary English or a
single letter ("Go", "R", "C", "Swift", "Excel", "Agile"). Ambiguous skills are
only accepted with the right capitalisation *and* a reason to believe the word
is a skill (see :mod:`resume_parser.skills`).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SkillDef:
    name: str
    aliases: tuple[str, ...]
    ambiguous: bool = False
    #: One-letter names need the strictest evidence of all.
    single_letter: bool = False


def _s(name: str, *aliases: str, ambiguous: bool = False, single: bool = False) -> SkillDef:
    return SkillDef(name, tuple(a.lower() for a in (name, *aliases)), ambiguous, single)


TAXONOMY: tuple[SkillDef, ...] = (
    # Languages
    _s("Python", "python3"),
    _s("Java"),
    _s("JavaScript", "ecmascript", "es6"),
    _s("TypeScript"),
    _s("C", ambiguous=True, single=True),
    _s("C++", "cpp"),
    _s("C#", "c-sharp"),
    _s("Go", "golang", ambiguous=True),
    _s("R", ambiguous=True, single=True),
    _s("Rust", ambiguous=True),
    _s("Ruby", ambiguous=True),
    _s("Swift", ambiguous=True),
    _s("Kotlin"),
    _s("Scala"),
    _s("PHP"),
    _s("Perl"),
    _s("Julia", ambiguous=True),
    _s("MATLAB"),
    _s("SQL"),
    _s("NoSQL"),
    _s("HTML", "html5"),
    _s("CSS", "css3"),
    _s("Bash", "shell scripting"),
    _s("PowerShell"),
    _s(".NET", "dotnet", ".net core"),
    _s("ASP.NET"),
    _s("Objective-C"),
    # Web and application frameworks
    _s("React", "react.js", "reactjs"),
    _s("Angular", "angularjs"),
    _s("Vue.js", "vue", "vuejs"),
    _s("Next.js", "nextjs"),
    _s("Node.js", "nodejs"),
    _s("Express.js", "expressjs"),
    _s("Django"),
    _s("Flask"),
    _s("FastAPI"),
    _s("Spring Boot", "spring framework"),
    _s("Ruby on Rails", "rails"),
    _s("Laravel"),
    _s("GraphQL"),
    _s("gRPC"),
    _s("REST APIs", "rest api", "restful apis", "restful api", "rest"),
    _s("Microservices", "microservice"),
    # Data and machine learning
    _s("Pandas"),
    _s("NumPy"),
    _s("scikit-learn", "sklearn"),
    _s("TensorFlow"),
    _s("PyTorch"),
    _s("Keras"),
    _s("Spark", "apache spark", "pyspark", ambiguous=True),
    _s("Kafka", "apache kafka"),
    _s("Airflow", "apache airflow"),
    _s("dbt"),
    _s("Hadoop"),
    _s("Hive"),
    _s("Machine Learning"),
    _s("Deep Learning"),
    _s("NLP", "natural language processing"),
    _s("Computer Vision"),
    _s("LLMs", "llm", "large language models"),
    _s("Data Modeling", "data modelling"),
    _s("ETL"),
    _s("Statistics"),
    # Databases
    _s("PostgreSQL", "postgres"),
    _s("MySQL"),
    _s("MongoDB"),
    _s("Redis"),
    _s("Elasticsearch"),
    _s("SQLite"),
    _s("DynamoDB"),
    _s("Snowflake"),
    _s("BigQuery"),
    # Cloud and infrastructure
    _s("AWS", "amazon web services"),
    _s("Azure", "microsoft azure"),
    _s("GCP", "google cloud platform", "google cloud"),
    _s("Docker"),
    _s("Kubernetes", "k8s"),
    _s("Terraform"),
    _s("Ansible"),
    _s("Jenkins"),
    _s("CI/CD", "cicd"),
    _s("Linux"),
    _s("Nginx"),
    _s("Prometheus"),
    _s("Grafana"),
    _s("Git"),
    _s("GitHub"),
    _s("GitLab"),
    _s("GitHub Actions"),
    # Testing and tools
    _s("pytest"),
    _s("JUnit"),
    _s("Jest"),
    _s("Cypress"),
    _s("Selenium"),
    _s("Jira"),
    _s("Figma"),
    _s("Tableau"),
    _s("Power BI", "powerbi"),
    _s("Looker"),
    _s("Excel", "microsoft excel", ambiguous=True),
    # Practices
    _s("Agile", ambiguous=True),
    _s("Scrum"),
    _s("Test-Driven Development", "tdd"),
    _s("Unit Testing"),
    _s("Code Review"),
    _s("System Design"),
    _s("Project Management"),
)

BY_ALIAS: dict[str, SkillDef] = {alias: d for d in TAXONOMY for alias in d.aliases}
