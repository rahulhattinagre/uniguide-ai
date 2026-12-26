"""Coordinate-aware importer for MH CAP Crystal Reports. Run from the project root."""
import argparse
from decimal import Decimal
from pathlib import Path
import json
import re

import pymupdf

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PDFS = ROOT / "pdfs"


def scaled(value):
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,7})?", text) or Decimal(text) > 100:
        raise ValueError("Use a percentile from 0 to 100 with at most seven decimal places.")
    return int(Decimal(text) * 10_000_000)


def identify(page):
    text = " ".join(page.get_text().split())
    match = re.search(r"Maharashtra & Minority Seats of CAP Round (?:- )?(IV|III|II|I) for .*?(?:for the Year|A[.]Y[.]) (20\d\d-\d\d)", text)
    if not match:
        raise ValueError("Expected a Maharashtra & Minority first-year CAP cutoff report.")
    return match[2], match[1]


def parse_page(page, extra=None, previous=None):
    blocks = sorted((y, " ".join(t.split())) for x, y, _, _, t, *_ in page.get_text("blocks")
                    if x < 65 and 80 < y < 740)
    words = [(x, y, right, t, page.number+1) for x, y, right, _, t, *_ in page.get_text("words")]
    # Crystal Reports sometimes prints excess columns on an otherwise empty sheet.
    if extra is not None:
        if extra.get_text().strip() == "" or "Stage" in extra.get_text():
            raise ValueError("Unexpected continuation")
        words.extend((x+1693.5, y, right+1693.5, t, extra.number+1)
                     for x, y, right, _, t, *_ in extra.get_text("words"))
    institute = choice = pool = university = None
    rows = []
    for y, line in blocks:
        if m := re.match(r"^(\d{5}) - (.+)", line):
            institute = m.groups()
            # A vertical continuation may repeat the institute but omit the course.
            if (previous and previous["institute_code"]==institute[0]
                    and previous["page"]==page.number and previous["institute"]==institute[1]):
                choice = previous["choice_code"], previous["branch"]
                university = previous["university"]
        if m := re.match(r"^(\d{10}[A-Z]*) - (.+)", line):
            choice = m[1], m[2].split("Status:")[0].strip()
            pool = university = None
        if "Home University :" in line:
            university = line.split("Home University :")[-1].strip()
        if line == "State Level" or "Seats Allotted to" in line:
            pool = line
        if line != "Stage":
            continue
        if not (institute and choice and choice[0].startswith(institute[0]) and pool):
            raise ValueError("Missing course or seat pool")
        # Seat headings can wrap onto a second line. Group by horizontal centre.
        headers = {}
        for x, top, right, word, pg in sorted(words, key=lambda w:w[1]):
            if x > 65 and y-4 < top < y+14:
                mid = (x+right)/2
                col = next((k for k in headers if abs(k-mid)<8), mid)
                headers[col] = headers.get(col, "") + word
        if not headers or len(set(headers.values())) != len(headers):
            raise ValueError(f"Invalid headers {headers}")
        for top, stage in blocks:
            if top <= y+14:
                continue
            label = re.split(r"\s+\d+\s+\(",stage)[0]
            if not re.fullmatch(r"[IVX]+|I-Non (?:Defence|PWD)|MH",label):
                break
            for x, ty, _, rank, pg in words:
                if x < 65 or abs(ty-top)>2 or not rank.isdigit():
                    continue
                scores = [s for sx,sy,_,s,_ in words if abs(sx-x)<1 and 6<sy-ty<11]
                cols = [v for k,v in headers.items() if abs(k-x-21)<10]
                if len(cols)!=1 or len(scores)!=1 or not re.fullmatch(r"\(\d+\.\d+\)",scores[0]) or int(rank)<1:
                    raise ValueError(f"Ambiguous cell at {x}, {ty}")
                score = scores[0][1:-1]
                rows.append(dict(institute_code=institute[0], institute=institute[1],
                                 choice_code=choice[0], branch=choice[1], university=university,
                                 pool=pool, stage=label, seat=cols[0], merit=int(rank),
                                 percentile=score, scaled=scaled(score), page=pg))
    expected = sum(bool(re.fullmatch(r"\(\d+\.\d+\)",w[3])) for w in words)
    if not rows or expected != len(rows):
        raise ValueError(f"Found {len(rows)} of {expected} percentiles")
    return rows


def process(path):
    report = dict(file=path.name, issues=[])
    records = []
    with pymupdf.open(path) as doc:
        year, rnd = identify(doc[0])
        report.update(year=year, round=rnd, pages=len(doc))
        i = 0
        while i<len(doc):
            page = doc[i]
            extra = None
            if i+1<len(doc) and "State Common Entrance" not in doc[i+1].get_text():
                extra = doc[i+1]
            try:
                if identify(page)!=(year,rnd):
                    raise ValueError("Mixed years or rounds")
                batch = parse_page(page, extra, records[-1] if records else None)
                for row in batch:
                    row.update(year=year, round=rnd, source=path.name)
                records.extend(batch)
            except ValueError as exc:
                report["issues"].append(dict(page=i+1, continuation=extra is not None, error=str(exc)))
            i += 2 if extra is not None else 1
    report.update(records=len(records), institutes=len({r['institute_code'] for r in records}),
                  choices=len({r['choice_code'] for r in records}))
    return records, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-partial",action="store_true",help="Index only validated pages after reviewing report")
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    reports, keys = [], set()
    tmp = DATA / "cutoffs.tmp"
    with tmp.open("w",encoding="utf8") as out:
        for pdf in sorted(p for p in PDFS.iterdir() if p.suffix.lower()==".pdf"):
            rows, report = process(pdf)
            key = report["year"],report["round"]
            if key in keys:
                raise SystemExit(f"Duplicate year and round {key}. Keep one PDF per cycle and round.")
            keys.add(key)
            reports.append(report)
            print(pdf.name, len(rows), "records,", len(report["issues"]), "issues")
            for r in rows:
                print(json.dumps(r,ensure_ascii=False),file=out)
    (DATA/"last-import.json").write_text(json.dumps(reports,indent=2),encoding="utf8")
    if not reports or any(not r["records"] for r in reports) or (
            any(r["issues"] for r in reports) and not args.allow_partial):
        raise SystemExit("Import stopped. See data/last-import.json. Existing dataset unchanged.")
    tmp.replace(DATA/"cutoffs.jsonl")
    (DATA/"report.json").write_text(json.dumps(reports,indent=2),encoding="utf8")


if __name__ == "__main__":
    main()
