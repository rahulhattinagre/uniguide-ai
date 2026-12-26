"""Regression checks for the bundled 2025-26 Maharashtra reports."""
import unittest
from unittest.mock import patch
import json
from engine import Search, dataset
from extract import scaled, parse_page, PDFS, DATA
import pymupdf


class TestCAP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [r for r in dataset() if r["year"]=="2025-26" and r["round"]=="I"]
        if not cls.rows:
            raise unittest.SkipTest("These reference comparisons use the original 2025-26 Round I report")
        cls.engine = Search(cls.rows)

    def find(self,score,**kwargs):
        return self.engine.search("2025-26 / I",score,["GOPENS"],**kwargs)

    def test_precision(self):
        self.assertEqual(scaled("99.1234567"),991234567)
        for v in ("100.1","-1","nan","0.00000001","1e2",""):
            with self.assertRaises(ValueError):
                scaled(v)

    def test_first_page(self):
        with pymupdf.open(PDFS/self.rows[0]["source"]) as doc:
            rows = parse_page(doc[0])
            self.assertEqual(len(rows),97)
            self.assertEqual(sum(r["seat"]=="PWDROBCS" for r in rows),1)
            self.assertEqual(next(r["merit"] for r in rows if r["choice_code"]=="0100224210" and r["seat"]=="GOPENS"),9196)
            wide = parse_page(doc[1169],doc[1170])
            self.assertEqual(sum(r["page"]==1171 for r in wide),8)

    def test_boundary(self):
        opts = dict(branch="Computer Science and Engineering",institute="01002")
        self.assertEqual(len(self.find("97.3737374",**opts)),1)
        self.assertEqual(self.find("97.3737373",**opts),[])

    def test_full_result_set(self):
        results=self.find("100")
        self.assertGreater(len(results),512)
        self.assertCountEqual([(r['choice_code'],r['page'],r['scaled']) for r in results],
                              [(r['choice_code'],r['page'],r['scaled']) for r in self.rows if r["seat"]=="GOPENS"])

    def test_multiple_seats(self):
        seats=["GOPENS","GOBCS"]
        result=self.engine.search("2025-26 / I","92.50",seats,pool="State Level",stage="I")
        expected=[r for r in self.rows if r["seat"] in seats and r["pool"]=="State Level" and r["stage"]=="I" and r["scaled"]<=925000000]
        key=lambda r:(r["choice_code"],r["seat"],r["scaled"])
        self.assertCountEqual(list(map(key,result)),list(map(key,expected)))

    def test_ranking_preserves_records(self):
        vec=self.engine.vectors["Computer Science and Engineering"]
        with patch("engine.encoder") as enc:
            enc.return_value.query_embed.return_value=iter([type("Vector",(),{"tolist":lambda self:vec})()])
            ranked=self.find("100",topic="CSE")
        self.assertEqual(ranked[0]["branch"],"Computer Science and Engineering")
        self.assertCountEqual([r["choice_code"] for r in ranked],[r["choice_code"] for r in self.find("100")])

    def test_report(self):
        report=json.loads((DATA/"report.json").read_text(encoding="utf8"))
        self.assertTrue(all(not r["issues"] for r in report))
        self.assertEqual(len(self.rows),34433)
        self.assertEqual(self.engine.size,2179)


if __name__ == "__main__":
    unittest.main()
