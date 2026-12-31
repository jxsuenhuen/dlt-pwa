"""Offline checks. All synthetic settlements stay inside temporary directories."""
import copy
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import trial as t


class TrialTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = t.history(t.ROOT/"history.json")
        cls.lock = json.loads((t.HERE/"locks/27001.json").read_text())
        cls.day = date(2027,1,2)
        cls.at = t.cutoff(cls.day)
        cls.fixture = dict(issue="27001", date="2027-01-02",front=[1,2,3,4,5],back=[1,2])

    def test_rules(self):
        # Independent specification of 13 winning match patterns; all others lose.
        v19 = ["52","51","50","42","41","32","40","31 22","30 21 12 02"]
        v26 = ["52","51","50 42","41","40 32","31 22","30 21 12 02"]
        for issue,tiers in (("26013",v19),("26014",v26)):
            expected = {p:i for i,group in enumerate(tiers,1) for p in group.split()}
            for f in range(6):
                for b in range(3):
                    self.assertEqual(t.prize(issue,f,b),expected.get(f"{f}{b}",0))
        with self.assertRaises(ValueError):
            t.prize("19018",5,1)

    def test_no_cross_line_win(self):
        lines = [dict(front=[1,2,6,7,8],back=[3,4]),
                 dict(front=[3,9,10,11,12],back=[1,5]),
                 dict(front=[13,14,15,16,17],back=[6,7])]
        self.assertEqual(t.score(lines,self.fixture),[0,0,0])
        lines[0]["back"]=[2,4]
        self.assertEqual(t.score(lines,self.fixture),[7,0,0])
        lines[1]["front"]=[1,2,3,9,10]
        self.assertEqual(t.score(lines,self.fixture),[7,6,0])
        self.assertEqual(t.summarize([[7,6,0]])["winning_draws"],1)
        self.assertEqual(t.summarize([[7,6,0]])["winning_lines"],2)

    def test_invalid_ticket(self):
        for front in [[1,1,3,4,5],[0,1,2,3,4],[1,2,3,4,36],[1,2,3,4],[True,2,3,4,5]]:
            with self.assertRaises(ValueError):
                t.check_ticket(dict(front=front,back=[1,2]))

    def test_exact(self):
        self.assertEqual(t.exact(1)["counts_by_winning_lines"],[19996515,1429197])
        self.assertEqual(t.exact(3)["counts_by_winning_lines"],[17207127,4149579,69006,0])
        self.assertAlmostEqual(sum(i*c for i,c in enumerate(t.exact(3)["counts_by_winning_lines"])),
                               3*1429197)

    def test_equal_budget_no_lookahead(self):
        original = t.verify(self.lock,self.rows)
        changed = self.rows + [self.fixture,dict(self.fixture,issue="27002",date="2027-01-04")]
        self.assertEqual(t.verify(self.lock,changed), original)
        self.assertEqual(set(original),set(t.METHODS))
        self.assertTrue(all(len(a)==3 and t.disjoint(a) for a in original.values()))
        with self.assertRaises(ValueError):
            t.generate(changed[-120:],"27001")

    def test_stale_changed_or_invalid(self):
        rows = copy.deepcopy(self.rows)
        rows[-1]["front"] = [1,2,3,4,5]
        with self.assertRaises(ValueError):
            t.verify(self.lock,rows)
        lock = copy.deepcopy(self.lock)
        lock["entry_sha256"]["final"]="changed"
        with self.assertRaises(ValueError):
            t.verify(lock,self.rows)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"example.json"
            for r in [[self.rows[-1]]*2,[self.rows[-3],self.rows[-1]]]:
                p.write_text(json.dumps(r))
                with self.assertRaises(ValueError):
                    t.history(p)

    def test_cross_year_and_holidays(self):
        self.assertEqual(t.next_draw(date(2026,12,30)),self.day)
        self.assertEqual(t.next_draw(date(2027,2,3)),date(2027,2,15))
        self.assertEqual(t.next_draw(date(2027,9,29)),date(2027,10,6))
        for target,day in (("26151",self.day),("27002",self.day),("27001",date(2027,1,4))):
            with self.assertRaises(ValueError):
                t.lock_record(self.rows,target,day,self.at-timedelta(hours=3))
        with self.assertRaises(ValueError):
            t.lock_record(self.rows,"27001",self.day,self.at)
        with self.assertRaises(ValueError):
            t.lock_record(self.rows[:-1],"27001",self.day,self.at-timedelta(hours=3))

    def settle_fixture(self, **override):
        args = dict(lock=self.lock,rows=self.rows+[self.fixture], official=self.fixture,
                    url="https://example.invalid/synthetic",now=self.at+timedelta(hours=1),
                    commit="a"*40,published=self.at-timedelta(days=1))
        return t.settle(**(args|override))

    def test_no_unverified_or_late_result(self):
        for opts in [dict(official=dict(self.fixture,back=[3,4])),dict(published=self.at),
                     dict(now=self.at),dict(rows=self.rows),dict(url=""),dict(commit="")]:
            with self.assertRaises(ValueError):
                self.settle_fixture(**opts)

    def test_append_only_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(t,"HERE",Path(tmp)):
            path=Path(tmp)/"locks"/"27001.json"
            t.write_once(path,self.lock)
            with self.assertRaises(FileExistsError):
                t.write_once(path,{})
            self.assertEqual(t.progress(self.rows)["models"],{})
            settled = self.settle_fixture()
            result = Path(tmp)/"settled"/"27001.json"
            t.write_once(result,settled)
            with self.assertRaises(FileExistsError):
                t.write_once(result,{})
            new=self.rows+[self.fixture]
            self.assertEqual(t.progress(new)["settled"],1)
            settled["grades"]["freq120"]=[-1,0,0]
            result.write_text(json.dumps(settled))
            with self.assertRaises(ValueError):
                t.progress(new)

    def test_report_totals(self):
        report=json.loads((t.HERE/"backtest.json").read_text())
        self.assertEqual(report["input_sha256"],t.digest(self.rows[-1120:]))
        for model in report["models"].values():
            self.assertEqual(model["lines"],3000)
            self.assertEqual(model["draws"],1000)
            self.assertEqual(model["winning_lines"],
                             sum(sum(d.values()) for d in model["prizes_by_rule"].values()))
            self.assertEqual(model["winning_draws"],sum(b["winning_draws"] for b in model["blocks"]))
            self.assertEqual(model["disjoint_draws"],1000)
        self.assertEqual(report["models"]["final"]["winning_lines"],205)
        self.assertEqual(report["models"]["freq120"]["winning_lines"],207)


if __name__ == "__main__":
    unittest.main()
