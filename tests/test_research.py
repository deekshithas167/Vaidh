import unittest
from fastapi.testclient import TestClient
from src.app import app,research_index
from src.research import query_rows,score,is_allowed
class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ix=research_index();cls.client=TestClient(app)
    def test_full_index(self):
        self.assertEqual(self.ix.coverage["records"],244)
        self.assertEqual(self.ix.coverage["words"],1_000_000)
        self.assertEqual(self.ix.dense.shape[0],len(self.ix.passages))
    def test_filters(self):
        for q in query_rows():
            for method in ("sparse","dense","hybrid"):
                results,_=self.ix.search(q["question"],q,method)
                self.assertTrue(all(is_allowed(p,q) for p in results))
        q=next(q for q in query_rows() if q["query_id"]=="Q09")
        r,_=self.ix.search(q["question"],q,"hybrid",graph=True)
        self.assertTrue(r);self.assertTrue(all(p["document_type"]=="statutory_extract" for p in r))
    def test_sources(self):
        q=query_rows()[0];r,_=self.ix.search(q["question"],q)
        p=r[0]; resp=self.client.get("/law-source",params={"document_id":p["document_id"],"start":p["start"],"end":p["end"],"matter":"matter-b"})
        self.assertEqual(resp.status_code,200);self.assertIn("<mark>",resp.text)
    def test_petition_scope(self):
        self.assertEqual(self.client.get("/research",params={"matter":"matter-b","petition":True}).status_code,403)
        self.assertEqual(self.client.get("/research",params={"matter":"matter-a","petition":True}).status_code,200)
    def test_research_page(self):
        self.assertEqual(self.client.get("/research",params={"question":"Section 74 contractual penalty","graph":True}).status_code,200)
        self.assertEqual(self.client.get("/research-metrics").status_code,200)
if __name__=="__main__":unittest.main()
