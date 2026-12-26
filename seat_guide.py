"""Code reference. Availability comes from the active cutoff report."""
CATEGORIES = {
    "OPEN": "Open (no category reservation)",
    "SC": "Scheduled Caste (SC)",
    "ST": "Scheduled Tribe (ST)",
    "VJ": "Vimukta Jati (VJ / DT-A)",
    "NT1": "Nomadic Tribe B (NT-B)",
    "NT2": "Nomadic Tribe C (NT-C)",
    "NT3": "Nomadic Tribe D (NT-D)",
    "OBC": "Other Backward Class (OBC)",
    "SEBC": "Socially and Educationally Backward Class (SEBC)",
}
LEVELS = {"H": "Home University", "O": "Other than Home University", "S": "State Level"}
PREFIXES = {
    "G": "General", "L": "Ladies",
    "PWD": "Persons with Disabilities", "PWDR": "Persons with Disabilities (common reserved)",
    "DEF": "Defence", "DEFR": "Defence (common reserved)",
}
SPECIAL = {
    "TFWS": "Tuition Fee Waiver Scheme · All categories, income limit applies",
    "EWS": "Economically Weaker Section · EWS eligibility criteria apply",
    "MI": "Minority · Linguistic or religious minority",
    "ORPHANI": "Orphan · Institutional orphan",
    "ORPHANN": "Orphan · Non-institutional orphan",
    "ORPHAN": "Orphan · Subtype unspecified in the report",
}


def guide(available):
    """Include all requested entries, plus other codes printed in imported reports."""
    used = set()
    sections = []
    for title, prefixes in [
            ("General (G) Codes", ("G",)),
            ("Ladies (L) Codes", ("L",)),
            ("Persons with Disabilities (PWD / PWDR) Codes", ("PWD", "PWDR")),
            ("Defence (DEF / DEFR) Codes", ("DEF", "DEFR"))]:
        entries = []
        for prefix in prefixes:
            for category, meaning in CATEGORIES.items():
                for suffix, level in LEVELS.items():
                    code = prefix + category + suffix
                    if prefix in ("G","L") or code in available or code in {
                            "PWDOPENH","PWDOPENS","PWDSCS","PWDOBCH","PWDOBCS","PWDSEBCS",
                            "PWDRSCH","PWDRSCS","PWDRSTH","PWDRSTS","PWDRNT1S","PWDRNT2S",
                            "PWDROBCH","PWDROBCS","PWDRSEBCS","DEFOPENS","DEFSCS","DEFOBCS",
                            "DEFSEBCS","DEFRSCS","DEFRSTS","DEFRVJS","DEFRNT1S","DEFRNT2S",
                            "DEFRNT3S","DEFROBCS","DEFRSEBCS"}:
                        entries.append((code, PREFIXES[prefix] + " · " + meaning, level))
                        used.add(code)
        sections.append((title, entries))
    sections.append(("Standalone Special Quota Codes", [
        (code, desc, "State Level") for code, desc in SPECIAL.items()
        if code != "ORPHAN" or code in available]))
    other = sorted(set(available) - used - SPECIAL.keys())
    if other:
        sections.append(("Other reported codes", [(c, "Check the report legend and current brochure.", "") for c in other]))
    return sections
