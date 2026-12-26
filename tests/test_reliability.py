import unittest
from fastapi.testclient import TestClient
from src.app import app,registry,research_index
from src.claims import evaluate_claims
from src.performance import SearchCache
from src.minutes import minutes,display_role
class ReliabilityTests(unittest.TestCase):
    def setUp(self):self.c=TestClient(app)
    def test_claims(self):
        r=evaluate_claims(registry);self.assertEqual(r["n"],9)
        self.assertEqual(r["rows"][2]["status"],"supported")
        self.assertEqual(r["rows"][3]["status"],"unsupported")
        self.assertIsNone(r["rows"][6]["quote"])
        self.assertEqual(r["accuracy"],1.0)
    def test_client(self):
        for route in ("/claims","/meeting","/compare"):
            r=self.c.get(route,params={"matter":"matter-b"})
            self.assertNotIn("A-CEDAR-741",r.text);self.assertNotIn("Aster Components",r.text)
        self.assertEqual(self.c.get("/meeting-source",params={"matter":"matter-b","start":0,"end":5}).status_code,403)
    def test_cache_boundary(self):
        x=SearchCache();i=research_index()
        q="section 74 compensation"
        x.search(i,"matter-a",q,{});x.search(i,"matter-a",q,{})
        self.assertEqual(x.hits,1)
        x.search(i,"matter-b",q,{});self.assertEqual(x.hits,1)
        x.search(i,"matter-a",q,{},source_version="v2");self.assertEqual(x.hits,1)
    def test_minutes_unassigned(self):
        t="[M01] Alex: Someone needs to request a copy. We have not assigned a person or agreed a deadline."
        a=t.index("Someone");b=t.index("copy.")+5
        item=minutes([{"text":t[a:b],"start":a,"end":b}],["ACTION_ITEM"],t)["Pending actions"][0]
        self.assertEqual(item["owner"],"not stated");self.assertEqual(item["deadline"],"not stated")
    def test_display_guards(self):
        self.assertEqual(display_role("The invoice total is INR 90,000.", "LEGAL_REFERENCE"), "FACT")
        self.assertEqual(display_role("The reply puts the payment on 3 May 2025.", "DEADLINE"), "FACT")
        self.assertEqual(display_role("This is a preparation meeting.", "DEADLINE"), "REVIEW")
        self.assertEqual(display_role("Section 10 of the Act applies.", "LEGAL_REFERENCE"), "LEGAL_REFERENCE")
        self.assertEqual(display_role("by 5 May 2025.", "DEADLINE"), "DEADLINE")
    def test_deadline_attaches_only_to_adjacent_action(self):
        t="[M01] Alex: I will collect the report by 5 May 2025. I will request a copy. I will not submit it."
        spans=["I will collect the report","by 5 May 2025.","I will request a copy.","I will not submit it."]
        rows=[{"text":s,"start":t.index(s),"end":t.index(s)+len(s)} for s in spans]
        groups=minutes(rows,["ACTION_ITEM","DEADLINE","ACTION_ITEM","ACTION_ITEM"],t)
        a,b=groups["Pending actions"]
        self.assertEqual(a["deadline"],"5 May 2025")
        self.assertEqual(b["deadline"],"not stated")
        self.assertEqual(groups["Decisions"][0]["span"],spans[-1])
    def test_unrelated_send_not_cancelled(self):
        t="[M01] Alex: I will send the bank report. [M02] Kai: We have not agreed to send a demand letter."
        s="I will send the bank report."
        a=t.index(s)
        x=minutes([{"text":s,"start":a,"end":a+len(s)}],["ACTION_ITEM"],t)["Pending actions"][0]
        self.assertEqual(x["owner"],"Alex")
if __name__=="__main__":unittest.main()
