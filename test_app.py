import unittest
from unittest.mock import patch, Mock
from pathlib import Path
from tempfile import TemporaryDirectory
import app

class Tests(unittest.TestCase):
    def setUp(self):
        self.case=app.Case(service="Checkout",fault="Leak",minute=23,rate=2)
        self.request=Mock(headers={"x-rewind":"1"})

    def test_order(self):
        for fault in ("Leak","Burst"):
            self.case.fault=fault
            for rate in range(1,6):
                self.case.rate=rate
                for minute in range(60):
                    self.case.minute=minute
                    b,e,r=[app.simulate(self.case,a) for a in ("baseline","expand","repair")]
                    for alt in (e,r):
                        self.assertEqual(b["series"][:minute],alt["series"][:minute])
                        self.assertLessEqual(alt["total"],b["total"])
                    if fault=="Burst":
                        self.assertEqual(b["total"],73500)
                        self.assertEqual(b,r)
                    else:
                        self.assertLessEqual(r["total"],e["total"])

    def test_local(self):
        with TemporaryDirectory() as tmp,patch.object(app,"root",Path(tmp)),patch.object(app,"base",""):
            app.memory("retain",self.case,self.request)
            self.case.service="Billing"
            self.assertIn("Checkout",app.memory("recall",self.case,self.request)[0])
            self.case.fault="Burst"
            self.assertFalse(app.memory("recall",self.case,self.request))

    def test_remote(self):
        with patch.object(app,"base","https://example.invalid"),patch.object(app,"remote",return_value={"results":[{"text":"example"}]}) as remote:
            app.memory("retain",self.case,self.request)
            self.assertIn("items",remote.call_args.args[1])
            self.assertEqual(app.memory("recall",self.case,self.request),["example"])
            self.assertEqual(remote.call_args.args[0],"/recall")
