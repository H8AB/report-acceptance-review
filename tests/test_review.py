from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from scripts import render_review as review

ROOT = Path(__file__).resolve().parents[1]


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.old, self.before = review.read_review(ROOT / "examples/initial.json")
        self.new, self.after = review.read_review(ROOT / "examples/revised.json")

    def test_independent_risk(self):
        self.assertEqual((self.before, self.after), ("未通过", "通过"))
        self.assertIn("暂停采信", review.render(self.new, self.after))

    def test_missing(self):
        self.new.update(依据="缺失", 要求=[])
        self.assertEqual(review.validate(self.new), "无法判定")

    def test_incomplete(self):
        self.new.update(依据="不全")
        self.assertEqual(review.validate(self.new), "待核实")
        self.old.update(依据="不全")
        self.assertEqual(review.validate(self.old), "未通过")

    def test_preference(self):
        self.old["要求"][1]["性质"] = "偏好"
        self.assertEqual(review.validate(self.old), "通过")
        self.old["要求"][0]["性质"] = "偏好"
        self.assertEqual(review.validate(self.old), "待核实")

    def test_pending(self):
        self.old["要求"][1]["状态"] = "待核实"
        with self.assertRaises(ValueError):
            review.validate(self.old)
        self.old["发现"][0]["级别"] = "待核实"
        self.assertEqual(review.validate(self.old), "待核实")

    def test_partial(self):
        self.old["要求"][1]["状态"] = "部分满足"
        self.assertEqual(review.validate(self.old), "未通过")
        self.old["发现"][0]["级别"] = "建议"
        with self.assertRaises(ValueError):
            review.validate(self.old)

    def test_false_gap(self):
        self.old["要求"][1]["性质"] = "偏好"
        self.old["发现"][0]["级别"] = "待核实"
        with self.assertRaises(ValueError):
            review.validate(self.old)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            json.loads('{"报告":"A","报告":"B"}', object_pairs_hook=review.unique_keys)
        self.new["要求"][1]["编号"] = "R1"
        with self.assertRaises(ValueError):
            review.validate(self.new)

    def test_orphan(self):
        for links in (["X"], [], ["R2", "R2"]):
            self.old["发现"][0]["关联"] = links
            with self.assertRaises(ValueError):
                review.validate(self.old)

    def test_transition(self):
        def diff():
            return [(k, label) for k, label, *_ in review.compare(self.new, self.old)]
        self.assertEqual(diff(), [("R2", "状态变化")])
        self.new["要求"][1]["性质"] = "偏好"
        self.assertEqual(diff(), [("R2", "条款有变")])
        self.new["要求"][1]["编号"] = "R3"
        self.assertEqual(diff(), [("R2", "本次未列"), ("R3", "本次新增")])
        self.assertEqual(review.compare(self.old, self.old)[0][1], "仍需关注")

    def test_escape(self):
        self.old["要求"][1]["证据"] = self.new["报告"] = "<script>alert(1)</script>"
        doc = review.render(self.new, self.after, self.old)
        self.assertNotIn("<script>alert", doc)
        self.assertIn("&lt;script&gt;alert", doc)
        self.assertNotIn("@@", doc)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "验收.html"
            cmd = [sys.executable, str(ROOT / "scripts/render_review.py"),
                   str(ROOT / "examples/revised.json"), str(path),
                   "--previous", str(ROOT / "examples/initial.json")]
            subprocess.run(cmd, check=True, capture_output=True)
            self.assertIn("状态变化", path.read_text(encoding="utf-8"))
            path.write_bytes(b"saved")
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(path.read_bytes(), b"saved")
