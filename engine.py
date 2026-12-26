"""Exact nested filters plus optional BGE branch ranking in embedded Qdrant."""
from collections import defaultdict
from functools import lru_cache
import json
import os
import re
from threading import RLock
from qdrant_client import QdrantClient, models as qm
from extract import scaled, DATA
from preferences import ALL, Preferences

MODEL = "BAAI/bge-small-en-v1.5"
COLLECTION = "courses"
ALIASES = {"cse":"computer science and engineering", "it":"information technology",
           "entc":"electronics and telecommunication engineering",
           "aiml":"artificial intelligence and machine learning", "cs":"computer science",
           "ai":"artificial intelligence", "ml":"machine learning", "engg":"engineering"}


def normalize(text):
    return re.sub(r"\b\w+\b", lambda m: ALIASES.get(m[0], m[0]), text.lower()).strip()


@lru_cache(maxsize=1)
def encoder():
    os.environ.setdefault("HF_HUB_DISABLE_XET","1")
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=MODEL, threads=2, cache_dir=str(DATA/"models"))


def embeddings(branches):
    path = DATA/"branches.json"
    cache = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    vectors = cache["vectors"] if cache.get("model")==MODEL else {}
    missing = sorted(set(branches)-vectors.keys())
    if missing:
        print(f"Embedding {len(missing)} branch names. The first run downloads BGE.",flush=True)
        for name, vec in zip(missing, encoder().embed([normalize(b) for b in missing]),strict=True):
            vectors[name] = vec.tolist()
        path.write_text(json.dumps(dict(model=MODEL, vectors=vectors)),encoding="utf8")
    return vectors


def exact(key,value):
    return qm.FieldCondition(key=key,match=qm.MatchValue(value=value))


def dataset():
    with (DATA/"cutoffs.jsonl").open(encoding="utf8") as src:
        for line in src:
            yield json.loads(line)


class Search:
    def __init__(self, rows=None):
        self.db = QdrantClient(":memory:")
        self.lock = RLock()
        self.db.create_collection(COLLECTION,vectors_config=qm.VectorParams(size=384,distance=qm.Distance.COSINE))
        groups = {}
        self.preferences = Preferences()
        options = defaultdict(set)
        common = ("year","round","institute","institute_code","branch","choice_code","university","source")
        seen = set()
        for r in dataset() if rows is None else rows:
            key = (r["year"],r["round"],r["choice_code"])
            cell = (*key,r["pool"],r["seat"],r["stage"])
            if cell in seen or scaled(r["percentile"])!=r["scaled"] or r["merit"]<1:
                raise ValueError(f"Invalid or duplicate cutoff {cell}")
            seen.add(cell)
            city = self.preferences.city(r)
            if key not in groups:
                groups[key] = {**{k:r[k] for k in common}, "city":city, "cells":[]}
            group = groups[key]
            if group["city"]!=city or any(group[k]!=r[k] for k in common):
                raise ValueError(f"Inconsistent course {key}")
            group["cells"].append({k:v for k,v in r.items() if k not in common and k!="city"})
            for k in ("seat","pool","stage","branch","university"):
                if r[k]:
                    options[k].add(r[k])
            options["cycles"].add(r["year"]+" / "+r["round"])
        self.options = {k:sorted(v) for k,v in options.items()}
        self.options["cycles"].sort(key=lambda c: (-int(c[:4]), c.split(" / ")[1]))
        self.cycle_sizes = defaultdict(int)
        for group in groups.values():
            self.preferences.add(group)
            self.cycle_sizes[group["year"]+" / "+group["round"]] += 1
        self.options["by_cycle"] = self.preferences.choices()
        self.size = len(groups)
        self.rows = len(seen)
        self.vectors = embeddings(options["branch"])
        batch = []
        for i, payload in enumerate(groups.values()):
            batch.append(qm.PointStruct(id=i,vector=self.vectors[payload["branch"]],payload=payload))
            if len(batch)==128 or i+1==self.size:
                self.db.upsert(COLLECTION,batch)
                batch = []

    def ordered_search(self, cycle, score, seats, cities, branches):
        """Public form search. Both preference lists are mandatory and ordered."""
        self.preferences.validate(cycle, cities, branches, seats)
        # The public form requires an explicit choice. Empty internal lists omit that filter.
        return self.search(cycle, score, seats, cities=() if ALL in cities else cities,
                           branches=() if ALL in branches else branches)

    def search(self, cycle, score, seats, branch="", institute="", pool="", stage="", university="",
               topic="", *, cities=(), branches=()):
        limit = scaled(score)
        if cycle not in self.options["cycles"] or not seats or not set(seats)<=set(self.options["seat"]):
            raise ValueError("Select a valid report and at least one seat code.")
        year, rnd = cycle.split(" / ")
        topic = topic.strip()
        institute = institute.strip().casefold()
        if len(topic)>160 or len(institute)>160:
            raise ValueError("Search text is too long.")
        outer = [exact("year",year),exact("round",rnd)]
        city_order = {v:i for i,v in enumerate(cities, 1)}
        branch_order = {v:i for i,v in enumerate(branches, 1)}
        for key, selected in (("city",cities),("branch",branches)):
            if selected:
                outer.append(qm.FieldCondition(key=key, match=qm.MatchAny(any=list(selected))))
        if institute.isdigit() and len(institute)==5:
            outer.append(exact("institute_code",institute))
        inner = [qm.FieldCondition(key="seat",match=qm.MatchAny(any=seats)),
                 qm.FieldCondition(key="scaled",range=qm.Range(lte=limit))]
        for field,val,target in (("branch",branch,outer),("university",university,outer),
                                 ("pool",pool,inner),("stage",stage,inner)):
            if val:
                target.append(exact(field,val))
        # All constraints must hold for the SAME seat within a course.
        outer.append(qm.NestedCondition(nested=qm.Nested(key="cells",filter=qm.Filter(must=inner))))
        f = qm.Filter(must=outer)
        with self.lock:
            if topic:
                try:
                    query = next(encoder().query_embed(normalize(topic))).tolist()
                except Exception as exc:
                    raise RuntimeError("Could not load BGE. Check the model download or clear the topic for exact search.") from exc
                # Local collection size bounds the request, no arbitrary top-k cutoff.
                points = self.db.query_points(COLLECTION,query=query,query_filter=f,limit=self.size,
                        search_params=qm.SearchParams(exact=True),with_payload=True).points
            else:
                points = []
                offset = None
                while True:
                    batch,offset = self.db.scroll(COLLECTION,scroll_filter=f,limit=self.cycle_sizes[cycle],
                                                  offset=offset,with_vectors=False)
                    points.extend(batch)
                    if offset is None:
                        break
        results = []
        for point in points:
            course = point.payload
            if institute.isdigit() and len(institute) >= 5:
                if institute not in (course["institute_code"],course["choice_code"]):
                    continue
            elif institute and institute not in (course["institute"]+" "+course["choice_code"]).casefold():
                continue
            if (course["year"]!=year or course["round"]!=rnd or (branch and branch!=course["branch"])
                    or (university and university!=course["university"])):
                continue
            if (cities and course["city"] not in city_order) or (branches and course["branch"] not in branch_order):
                continue
            base = {k:v for k,v in course.items() if k!="cells"}
            base.update(city_preference=city_order.get(course["city"]),
                        branch_preference=branch_order.get(course["branch"]))
            for r in course["cells"]:
                if (r["seat"] not in seats or r["scaled"]>limit or (pool and pool!=r["pool"])
                        or (stage and stage!=r["stage"])):
                    continue
                results.append({**base,**r,"similarity":round(point.score,5) if topic else 0,
                                "margin":format((limit-r["scaled"])/10000000,".7f")})
        return sorted(results, key=lambda r: (r["city_preference"] or 0, r["branch_preference"] or 0,
                       -r["similarity"], -r["scaled"], r["choice_code"], r["seat"], r["stage"], r["pool"]))


if __name__ == "__main__":
    s = Search()
    print(f"Indexed {s.rows:,} cutoff records across {s.size:,} course and round combinations.")
    print("Reports:", ", ".join(s.options["cycles"]))
