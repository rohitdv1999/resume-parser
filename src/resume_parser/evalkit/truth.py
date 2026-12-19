"""Ground truth for one synthetic résumé, built from a seed.

The history is generated first, as facts (who worked where, in which months),
and only then rendered into a layout. That order matters: the expected answer is
never recovered from the rendered text, so the corpus cannot quietly agree with
the parser by construction.

Month arithmetic uses absolute month indices (``year * 12 + month - 1``) so
"total experience without double counting" has an independent definition here:
the size of a *set of months*, which cannot make the interval-merge mistakes the
parser's timeline could.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from itertools import pairwise

from . import data

#: What "Present" means in the corpus: June 2026. The parser is told the same.
AS_OF_MONTH = 2026 * 12 + 5
SEASONS = {"Spring": (3, 5), "Summer": (6, 8), "Fall": (9, 11)}


@dataclass(frozen=True, slots=True)
class TruthRole:
    title: str
    company: str
    location: str | None
    start: int  # absolute month index
    end: int | None  # None = current
    precision: str  # month | year | season
    season: str | None
    bullets: tuple[str, ...]

    def months(self) -> set[int]:
        """The months this role covers, under the same year-only convention the parser documents."""
        if self.precision == "year":
            first_year = self.start // 12
            if self.end is None:  # "2018 - Present" runs to the reference month itself
                return set(range(first_year * 12, AS_OF_MONTH + 1))
            years = max(1, self.end // 12 - first_year)
            return set(range(first_year * 12, first_year * 12 + 12 * years))
        end = AS_OF_MONTH if self.end is None else self.end
        return set(range(self.start, end + 1))


@dataclass(frozen=True, slots=True)
class TruthEducation:
    institution: str
    degree: str
    field_of_study: str | None
    start_year: int | None
    end_year: int
    end_month: int | None
    gpa: str | None


@dataclass(frozen=True, slots=True)
class TruthCert:
    name: str
    issuer: str
    year: int


@dataclass(frozen=True, slots=True)
class TruthProject:
    name: str
    technologies: tuple[str, ...]
    bullets: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Truth:
    seed: int
    name: str
    email: str
    phone: str
    phone_digits: str
    location: str
    linkedin: str
    github: str
    summary: str
    skills_listed: tuple[str, ...]
    skills_unknown: tuple[str, ...]
    skills_mentioned: tuple[str, ...]
    roles: tuple[TruthRole, ...]
    education: tuple[TruthEducation, ...]
    certs: tuple[TruthCert, ...]
    projects: tuple[TruthProject, ...]
    #: Generation choices the renderer reads (date style, order, ...).
    style: dict[str, str] = field(default_factory=dict)

    def total_months(self) -> int:
        covered: set[int] = set()
        for role in self.roles:
            covered |= role.months()
        return len(covered)

    def gaps(self, minimum: int = 3) -> list[tuple[int, int]]:
        """Runs of uncovered months of at least ``minimum`` between covered ones."""
        covered = sorted(set().union(*(r.months() for r in self.roles)))
        out: list[tuple[int, int]] = []
        for a, b in pairwise(covered):
            if b - a - 1 >= minimum:
                out.append((a + 1, b - 1))
        return out

    def overlaps(self, minimum: int = 2) -> list[tuple[int, int]]:
        out: list[tuple[int, int]] = []
        for i, a in enumerate(self.roles):
            for b in self.roles[i + 1 :]:
                shared = sorted(a.months() & b.months())
                if len(shared) >= minimum:
                    out.append((shared[0], shared[-1]))
        return sorted(out)


def month_label(index: int) -> str:
    return f"{index // 12}-{index % 12 + 1:02d}"


def _bullets(rng: random.Random, pool: list[str], mentioned: set[str]) -> tuple[str, ...]:
    out: list[str] = []
    for _ in range(rng.randint(2, 4)):
        n = rng.choice((12, 20, 30, 35, 40, 45, 60))
        outcome = rng.choice(data.OUTCOMES).format(n=n, a=n - 18)
        if rng.random() < 0.65:
            t1, t2 = rng.sample(pool, 2)
            template = rng.choice(data.TECH_BULLETS)
            uses = [t for t, slot in ((t1, "{t1}"), (t2, "{t2}")) if slot in template]
            mentioned.update(uses)
            out.append(
                template.format(
                    obj=rng.choice(data.OBJECTS),
                    t1=t1,
                    t2=t2,
                    n=rng.randint(2, 9),
                    unit=rng.choice(data.UNITS),
                    outcome=outcome,
                )
            )
        else:
            out.append(rng.choice(data.PLAIN_BULLETS).format(n=n, outcome=outcome))
    # Identical bullets inside one role would be indistinguishable in a set.
    return tuple(dict.fromkeys(out))


def build_truth(seed: int) -> Truth:
    rng = random.Random(seed)
    first, last = rng.choice(data.FIRST_NAMES), rng.choice(data.LAST_NAMES)
    city, region = rng.choice(data.CITIES) if rng.random() < 0.85 else rng.choice(data.INTL_CITIES)
    slug = f"{first}{last}".lower()
    digits = "512555" + f"01{rng.randint(0, 99):02d}"
    phone_style = rng.choice(("paren", "dash", "plus"))
    phone = {
        "paren": f"({digits[:3]}) {digits[3:6]}-{digits[6:]}",
        "dash": f"{digits[:3]}-{digits[3:6]}-{digits[6:]}",
        "plus": f"+1 {digits[:3]} {digits[3:6]} {digits[6:]}",
    }[phone_style]

    safe = rng.sample(data.SAFE_SKILLS, rng.randint(7, 11))
    ambiguous = rng.sample(data.AMBIGUOUS_SKILLS, rng.randint(0, 3))
    unknown = rng.sample(data.UNKNOWN_SKILLS, rng.randint(1, 3))
    listed = safe + ambiguous
    mentioned: set[str] = set()
    mention_pool = safe + [s for s in rng.sample(data.SAFE_SKILLS, 4) if s not in safe]

    precision = rng.choices(("month", "year"), weights=(0.75, 0.25))[0]
    roles = _history(rng, mention_pool, mentioned, precision, city, region)
    years = max(1, (max(r.end or AS_OF_MONTH for r in roles) - min(r.start for r in roles)) // 12)

    education: list[TruthEducation] = []
    for _ in range(rng.choice((1, 1, 2))):
        degree, subject = rng.choice(data.DEGREES)
        end_year = 2005 + rng.randint(0, 17)
        gpa = f"{rng.choice((3.4, 3.5, 3.7, 3.8, 3.9))}/4.0" if rng.random() < 0.3 else None
        education.append(
            TruthEducation(
                rng.choice(data.SCHOOLS),
                degree,
                subject,
                end_year - rng.choice((2, 4)) if rng.random() < 0.6 else None,
                end_year,
                rng.randint(5, 6) if rng.random() < 0.3 else None,
                gpa,
            )
        )
    certs = [
        TruthCert(name, issuer, 2015 + rng.randint(0, 10))
        for name, issuer in rng.sample(data.CERTS, rng.randint(0, 3))
    ]
    projects = [
        TruthProject(
            name,
            tuple(rng.sample(data.SAFE_SKILLS, 2)),
            (rng.choice(data.PROJECT_LINES),),
        )
        for name in rng.sample(data.PROJECT_NAMES, rng.choice((0, 0, 1, 2)))
    ]
    summary = " ".join(part.format(y=years) for part in rng.sample(data.SUMMARY_PARTS, rng.randint(2, 3)))
    style = {
        "date": rng.choice(("mon", "month", "mm", "iso")),
        "dash": rng.choice((" – ", " - ", " — ", " to ")),
        "present": rng.choice(("Present", "Current")),
        "order": rng.choice(("title_first", "company_first", "stacked", "inline_at")),
        "contact_sep": rng.choice((" | ", " • ", " · ")),
        "phone": phone_style,
        "headings": str(rng.randint(0, 2)),
        "skills": rng.choice(("labelled", "flat", "stacked")),
        "cert": rng.choice(("dash", "comma", "year")),
        "link_label": rng.choice(("yes", "no", "no")),
    }
    return Truth(
        seed=seed,
        name=f"{first} {last}",
        email=f"{first}.{last}".lower() + "@example.com",
        phone=phone,
        phone_digits=digits,
        location=f"{city}, {region}",
        linkedin=f"https://www.linkedin.com/in/{slug}",
        github=f"github.com/{slug}",
        summary=summary,
        skills_listed=tuple(listed),
        skills_unknown=tuple(unknown),
        skills_mentioned=tuple(sorted(mentioned - set(listed))),
        roles=tuple(roles),
        education=tuple(education),
        certs=tuple(certs),
        projects=tuple(projects),
        style=style,
    )


def _history(
    rng: random.Random, pool: list[str], mentioned: set[str], precision: str, city: str, region: str
) -> list[TruthRole]:
    """Chronological roles with promotions, gaps, overlaps and an optional internship."""
    count = rng.randint(2, 5)
    cursor = (2008 + rng.randint(0, 8)) * 12 + rng.randint(0, 11)
    roles: list[TruthRole] = []
    company = rng.choice(data.COMPANIES)
    if rng.random() < 0.25:
        season = rng.choice(tuple(SEASONS))
        lo, hi = SEASONS[season]
        year = cursor // 12 - 1
        roles.append(
            TruthRole(
                rng.choice(data.INTERN_TITLES),
                rng.choice(data.COMPANIES),
                f"{city}, {region}",
                year * 12 + lo - 1,
                year * 12 + hi - 1,
                "season",
                season,
                _bullets(rng, pool, mentioned)[:2],
            )
        )
    year_based = precision == "year"
    for index in range(count):
        if index and rng.random() < 0.3:
            title = rng.choice([t for t in data.TITLES if t != roles[-1].title])  # promotion
            location = roles[-1].location  # same employer, same office
        else:
            location = None if rng.random() < 0.3 else f"{city}, {region}"
            company = rng.choice([c for c in data.COMPANIES if c != company])
            title = rng.choice(data.TITLES)
            roll = rng.random()
            if index and roll < 0.2:
                cursor += 12 * rng.randint(1, 2) if year_based else rng.randint(4, 10)  # a gap
            elif index and roll < 0.35:
                cursor -= 12 if year_based else rng.randint(3, 6)  # a concurrent role
        start = (cursor // 12) * 12 if year_based else cursor
        current = index == count - 1 and rng.random() < 0.6
        if year_based:
            end = None if current else start + 12 * rng.randint(1, 4)
        else:
            end = None if current else start + rng.randint(10, 40)
        roles.append(
            TruthRole(
                title,
                company,
                location,
                start,
                end,
                precision,
                None,
                _bullets(rng, pool, mentioned),
            )
        )
        if end is None:
            break
        cursor = end if year_based else end + 1
    return roles
