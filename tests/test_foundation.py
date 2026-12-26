import unittest
from fastapi.testclient import TestClient
from src.app import app,registry
from src.documents import ROOT,payment,prepare_passages,entities
class FoundationTests(unittest.TestCase):
    def setUp(self):self.client=TestClient(app)
    def test_duplicate(self):
        p="data/raw_pdfs/statute_contract_source_hi_duplicate.pdf"
        q="data/raw_pdfs/statute_contract_source_hi.pdf"
        self.assertEqual(registry.aliases[p],registry.aliases[q])
        r=self.client.post("/upload",data={"matter":"matter-a","scope":"public","language":"hi","page_number":2},
          files={"file":("duplicate.pdf",(ROOT/p).read_bytes(),"application/pdf")},follow_redirects=False)
        self.assertEqual(r.status_code,303)
        self.assertIn("Duplicate",r.headers["location"])
    def test_revision(self):
        original="matter-a-response~v1"; corrected="matter-a-response~v2"
        first=payment(registry.extract("matter-a-petition~v1","matter-a")["text"])
        self.assertIsNone(first["date"]["value"])
        self.assertEqual(first["amount"]["value"],"INR 80,000")
        self.assertEqual(payment(registry.extract(original,"matter-a")["text"])["date"]["value"],"28 March 2026")
        self.assertEqual(payment(registry.extract(corrected,"matter-a")["text"])["date"]["value"],"30 March 2026")
        page=self.client.get("/compare",params={"matter":"matter-a","reply":corrected}).text
        self.assertIn("30 March 2026",page)
        old=self.client.get("/source",params={"matter":"matter-a","key":original}).text
        self.assertIn("28 March 2026",old);self.assertIn("newer copy",old)
    def test_privacy(self):
        for route in ["/source","/page.png"]:
            self.assertEqual(self.client.get(route,params={"matter":"matter-b","key":"matter-a-petition~v1"}).status_code,403)
        for route in ["/","/compare","/checks"]:
            response=self.client.get(route,params={"matter":"matter-b"})
            self.assertNotIn("A-CEDAR-741",response.text)
            self.assertNotIn("matter-a-petition~v1",response.text)
        self.assertIn("INR 160,000",self.client.get("/compare",params={"matter":"matter-b"}).text)
    def test_failure(self):
        r=self.client.post("/upload",data={"matter":"matter-a"},files={"file":("broken.pdf",b"not a pdf","application/pdf")})
        self.assertIn("Import failed at PDF validation",r.text)
    def test_negation(self):
        self.assertEqual(payment("The invoice has NOT been fully paid.")["status"]["value"],"Not fully paid")
        self.assertEqual(payment("The invoice was fully paid.")["status"]["value"],"Fully paid")
    def test_party_names(self):
        for matter,key,expected in [("matter-a","matter-a-petition~v1",{"aster components","horizon assemblies"}),("matter-b","matter-b-note~v1",{"malabar trading","coastal devices"})]:
            d=registry.extract(key,matter)
            found={x["text"].lower() for x in d["entities"] if x["label"]=="PARTY"}
            self.assertTrue(expected.issubset(found))
            self.assertTrue(all(d["text"][x["start"]:x["end"]]==x["text"] for x in d["entities"]))
        x=entities("Dr. Jane Doe checked the file.")
        self.assertTrue(any(i["label"]=="PERSON" and i["text"]=="Jane Doe" for i in x))
    def test_coverage(self):
        docs,ps=prepare_passages()
        self.assertEqual(len(docs),244);self.assertEqual(sum(len(x["text"].split()) for x in docs),1_000_000)
        byid={d["document_id"]:d["text"] for d in docs}
        self.assertEqual(set(byid),{p["document_id"] for p in ps})
        self.assertTrue(all(byid[p["document_id"]][p["start"]:p["end"]]==p["text"] for p in ps))
if __name__=="__main__":unittest.main()
