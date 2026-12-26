"""Exercise the five-field search endpoint using the active files. No Ollama needed."""
import io
import json
import unittest
from unittest.mock import patch

import app
from engine import dataset
from seat_guide import guide


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = app.search.options["by_cycle"]
        cls.cycle = app.search.options["cycles"][0]
        cls.options = cls.catalog[cls.cycle]

    def setUp(self):
        self.client=app.app.test_client()
        no_model = patch.object(app, "model", "")
        no_model.start()
        self.addCleanup(no_model.stop)

    def test_sources_and_form(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code,200)
        text = response.get_data(as_text=True)
        self.assertEqual(text.count("<label for="),5)
        for label in ("Rank by interest","More filters","Exact branch","Institute name or code"):
            self.assertNotIn(label,text)
        for r in app.reports:
            with self.client.get("/source/"+r["file"]) as res:
                self.assertEqual(res.status_code,200)
                self.assertEqual(res.mimetype,"application/pdf")
        self.assertEqual(self.client.get("/source/app.py").status_code,404)

    def test_guide(self):
        entries = [c for _, items in guide(app.search.options["seat"]) for c,_,_ in items]
        self.assertEqual(len(entries),len(set(entries)))
        self.assertTrue(set(app.search.options["seat"])<=set(entries))
        self.assertTrue(set("GOPENS LNT3O PWDRSTH PWDROBCH DEFRSEBCS TFWS MI EWS ORPHANI ORPHANN".split())<=set(entries))

    def test_all_rounds(self):
        expected={
            "2026-27":["91.7858261","93.8941980","92.5616727","92.3369677"],
            "2025-26":["88.9550679","88.2484746","90.6688280","91.7377622"],
        }
        order = [year+" / "+rnd for year in expected for rnd in ["I","II","III","IV"]]
        self.assertEqual(app.search.options["cycles"],order)
        for year, scores in expected.items():
            for rnd, score in zip(["I","II","III","IV"],scores):
                response=self.client.post("/search",data=dict(cycle=year+" / "+rnd,seat="GOPENS",
                          score="100",branch="Civil Engineering",city="Amravati"))
                rows=[r for r in response.json["rows"] if r["institute_code"]=="01002" and r["stage"]=="I"]
                self.assertEqual([r["percentile"] for r in rows],[score])
                self.assertEqual(rows[0]["source"],f"MH-CAP-{rnd}-{year}.pdf")

    def test_pune_example(self):
        query=dict(cycle="2026-27 / III",seat="GOPENH",score="88.56",city=["Pune","Baramati"],
                   branch=["Artificial Intelligence and Data Science","Artificial Intelligence (AI) and Data Science"])
        rows=self.client.post("/search",data=query).json["rows"]
        self.assertEqual([r["institute_code"] for r in rows],["06794","06206","06144","06622","06759","06808","06138"])
        self.assertEqual(rows[0]["choice_code"],"0679499510")
        self.assertEqual(rows[0]["page"],1315)

    def test_all_independently_and_together(self):
        cycle="2026-27 / I"
        base=[r for r in dataset() if r["year"]=="2026-27" and r["round"]=="I" and
              r["seat"]=="GOPENS" and r["scaled"]<=995000000]
        for cities, branches in [(["All"],["All"]),(["All"],["Civil Engineering","Mechanical Engineering"]),
                                 (["Nagpur","Pune"],["All"])]:
            query=dict(cycle=cycle,score="99.5",seat="GOPENS",city=cities,branch=branches)
            rows=self.client.post("/search",data=query).json["rows"]
            expected=[r for r in base if ("All" in cities or app.search.preferences.city(r) in cities)
                      and ("All" in branches or r["branch"] in branches)]
            identity=lambda r:(r["choice_code"],r["seat"],r["pool"],r["stage"],r["scaled"])
            self.assertCountEqual(list(map(identity,rows)),list(map(identity,expected)))
            ranks=[(cities.index(r["city"]) if "All" not in cities else 0,
                    branches.index(r["branch"]) if "All" not in branches else 0,
                    -r["scaled"]) for r in rows]
            self.assertTrue(rows)
            self.assertEqual(ranks,sorted(ranks))

    def test_validation(self):
        o = self.options
        data=dict(cycle=self.cycle,score="100",seat=o["seat"][0],city=o["city"][0],branch=o["branch"][0])
        for field,invalid in (("cycle","unknown"),("score","101"),("seat",""),("city",[]),("branch",[]),
                              ("city","invalid"),("branch","invalid"),("city",[data["city"]]*2),
                              ("branch",[data["branch"]]*2),("city",o["city"][:7]),("branch",o["branch"][:13]),
                              ("city",["All","Pune"]),("branch",["All",data["branch"]]),("cycle","")):
            with self.subTest(field=field,invalid=invalid):
                response=self.client.post("/search",data={**data,field:invalid})
                self.assertEqual(response.status_code,400)
                self.assertIn('error',response.json)

    def test_seat_selection_limits(self):
        query = dict(cycle=self.cycle, score="100", city="Amravati", branch="Civil Engineering")
        codes = ["GOPENS"] + [c for c in self.options["seat"] if c != "GOPENS"][:6]
        self.assertEqual(len(codes), 7)
        for seats in ([], codes, codes[:1] * 2, ["All"], ["GOPENS", "unknown"]):
            with self.subTest(seats=seats):
                reply = self.client.post("/search", data={**query, "seat": seats})
                self.assertEqual(reply.status_code, 400)
                self.assertIn("seat type", reply.json["error"])
        for seats in (codes[:1], codes[:6]):
            with self.subTest(seats=seats):
                reply = self.client.post("/search", data={**query, "seat": seats})
                self.assertEqual(reply.status_code, 200)
                self.assertTrue(reply.json["rows"])
                self.assertTrue(all(row["seat"] in seats for row in reply.json["rows"]))

    def test_dropdowns_by_report(self):
        available={c:dict(city=set(),branch=set(),seat=set()) for c in self.catalog}
        for r in dataset():
            d=available[r["year"]+" / "+r["round"]]
            d["city"].add(app.search.preferences.city(r))
            d["branch"].add(r["branch"])
            d["seat"].add(r["seat"])
        for cycle,fields in available.items():
            for k,values in fields.items():
                self.assertCountEqual(self.catalog[cycle][k],values)

    def test_order_and_completeness(self):
        def pick(field,preferred):
            opts=self.options[field]
            return list(dict.fromkeys([s for s in preferred if s in opts]+opts))[:{"city":6,"branch":12,"seat":2}[field]]
        cities=pick('city',["Pune","Mumbai","Navi Mumbai","Nagpur"])
        branches=pick('branch',["Mechanical Engineering","Civil Engineering","Computer Engineering","Information Technology"])
        seats=pick('seat',["GOPENS","GOPENH"])[:2]
        matches=[]
        for r in dataset():
            if (r["year"]+" / "+r["round"]==self.cycle and r["seat"] in seats and
                    r["branch"] in branches and r["scaled"]<=999000000):
                city=app.search.preferences.city(r)
                if city in cities:
                    matches.append({**r,"city":city})
        for _ in range(2):
            query=dict(cycle=self.cycle,score="99.9",city=cities,branch=branches,seat=seats)
            response=self.client.post("/search",data=query)
            self.assertEqual(response.status_code,200)
            rows=response.json["rows"]
            identity=lambda r:(r["choice_code"],r["seat"],r["pool"],r["stage"],r["scaled"],r["city"])
            self.assertCountEqual(list(map(identity,rows)),list(map(identity,matches)))
            ranks=[(cities.index(r["city"])+1,branches.index(r["branch"])+1,-r["scaled"]) for r in rows]
            self.assertEqual(sorted(ranks),ranks)
            self.assertEqual(ranks,[(r["city_preference"],r["branch_preference"],-r["scaled"]) for r in rows])
            cities.reverse()
            branches.reverse()

    @patch.object(app,"model","test")
    def test_grammar(self):
        for text,mode in [("An invented cutoff of 91","Local template"),("The search found {count} matching records.","Ollama")]:
            answer=json.dumps(dict(opening=text,order="Sorted by your city order, then branch order, then highest cutoff."))
            response=io.BytesIO(json.dumps({"response":answer}).encode())
            with patch("urllib.request.urlopen",return_value=response):
                summary,writer=app.introduction(4)
                self.assertTrue(writer.startswith(mode))
                self.assertNotIn("91",summary)
