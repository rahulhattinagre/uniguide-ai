"""Local application. Run python app.py from the extracted project."""
import json
import os
import urllib.request
from flask import Flask, render_template, request, jsonify, send_from_directory
from engine import Search
from seat_guide import guide
from preferences import ALL, LIMITS
from extract import DATA, PDFS

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32_768
search = Search()
reports = json.loads((DATA/"report.json").read_text(encoding="utf8"))
reports.sort(key=lambda report: (-int(report["year"][:4]),report["round"]))
model = os.getenv("OLLAMA_MODEL","").strip()


def introduction(count, all_cities=False, all_branches=False):
    # A constrained grammar keeps every numeric fact in application code.
    default = "Sorted by your city order, then branch order, then highest cutoff."
    alternative = "City comes first, followed by branch. Higher cutoffs appear first within each pair."
    if all_cities and all_branches:
        default = "All cities and branches, sorted by highest cutoff first."
        alternative = "Results are sorted by cutoff, highest first."
    elif all_cities:
        default = "All cities, sorted by your branch order, then highest cutoff."
        alternative = "Your branch order comes first, with higher cutoffs first in each branch."
    elif all_branches:
        default = "All branches, sorted by your city order, then highest cutoff."
        alternative = "Your city order comes first, with higher cutoffs first in each city."
    if not count:
        return "No historical records match these filters.", "Local template"
    if not model:
        return default, "Local template"
    first = ["The search found {count} matching records.", "Your filters matched {count} records."] if count!=1 else [
             "The search found one matching record.", "One record matched your filters."]
    second = [default, alternative]
    spec = {"type":"object","properties":{"opening":{"type":"string","enum":first},
            "order":{"type":"string","enum":second}},"required":["opening","order"],"additionalProperties":False}
    body = dict(model=model,stream=False,format=spec,options={"temperature":0.2,"num_predict":100},
                prompt="Write a short friendly introduction for students. Combine an opening and a sort explanation from the JSON schema. Keep placeholders unchanged. Choices: "+json.dumps([first,second]))
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                    data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=15) as response:
            intro = json.loads(json.load(response)["response"])
        if intro["opening"] in first and intro["order"] in second:
            return intro["opening"].format(count=count)+" "+intro["order"], "Ollama"
    except (OSError,ValueError,KeyError,TypeError):
        pass
    return default, "Local template · Ollama unavailable or invalid response"


@app.get("/")
def home():
    return render_template("index.html",opts=search.options, reports=reports, limits=LIMITS,
                           guide=guide(search.options["seat"]), unmapped=search.preferences.unmapped)


@app.post("/search")
def run():
    f = request.form
    try:
        cities, branches = f.getlist("city"), f.getlist("branch")
        rows = search.ordered_search(f.get("cycle",""), f.get("score",""), f.getlist("seat"),
                                     cities, branches)
        summary,writer = introduction(len(rows), ALL in cities, ALL in branches)
        return jsonify(rows=rows,summary=summary,writer=writer)
    except (ValueError,RuntimeError) as exc:
        return jsonify(error=str(exc)),400


@app.get("/source/<name>")
def source(name):
    if name not in {r["file"] for r in reports}:
        return "",404
    return send_from_directory(PDFS,name,mimetype="application/pdf")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT","5050")), debug=False)
