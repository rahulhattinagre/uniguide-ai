"""Local institute directory and exact, ordered choices for the five-field form."""
import csv
from pathlib import Path
from collections import defaultdict

ALL = "All"
LIMITS = {"seat": 6, "city": 6, "branch": 12}
UNLISTED = "City unlisted"
DIRECTORY = Path(__file__).with_name("institute_cities.csv")


def read_cities(path=DIRECTORY):
    cities = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            code = row["institute_code"].strip().zfill(5)
            if not code.isdecimal() or len(code) != 5 or code in cities or not row["city"].strip():
                raise ValueError(f"Check the institute_cities.csv entry for {code}")
            cities[code] = row["city"].strip()
    return cities


class Preferences:
    def __init__(self):
        self.directory = read_cities()
        self._sets = defaultdict(lambda: {"city": set(), "branch": set(), "seat": set()})
        self.unmapped = {}

    def city(self, record):
        code = str(record["institute_code"]).zfill(5)
        city = (record.get("city") or "").strip() or self.directory.get(code)
        if not city:
            self.unmapped[code] = record["institute"]
        return city or UNLISTED

    def add(self, group):
        options = self._sets[group["year"] + " / " + group["round"]]
        options["city"].add(group["city"])
        options["branch"].add(group["branch"])
        options["seat"].update(cell["seat"] for cell in group["cells"])

    def choices(self):
        return {cycle: {k: sorted(v, key=str.casefold) for k, v in opts.items()}
                for cycle, opts in self._sets.items()}

    def validate(self, cycle, cities, branches, seats):
        if cycle not in self._sets:
            raise ValueError("Select a valid academic year and CAP round.")
        allowed = self._sets[cycle]
        for field, values, plural in (("city", cities, "cities"), ("branch", branches, "branches")):
            maximum = LIMITS[field]
            if len(values) == 1 and values[0] == ALL:
                continue
            if ALL in values:
                raise ValueError(f"Choose All or individual {plural}, not both.")
            if not 1 <= len(values) <= maximum or len(set(values)) != len(values):
                raise ValueError(f"Choose 1 to {maximum} different {plural}, or choose All.")
            if not set(values) <= allowed[field]:
                raise ValueError(f"Choose {plural} listed for this round.")
        maximum = LIMITS["seat"]
        if not 1 <= len(seats) <= maximum or len(set(seats)) != len(seats):
            raise ValueError(f"Choose 1 to {maximum} different seat types.")
        if not set(seats) <= allowed["seat"]:
            raise ValueError("Choose only seat types listed for this round.")
