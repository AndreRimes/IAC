"""Offline regression checks for the Cube PR gate and Git pre-push hook."""

import argparse
from collections import Counter
from contextlib import chdir, redirect_stdout
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

FILES = Path(__file__).resolve().parents[1] / "files"
spec = importlib.util.spec_from_file_location("sonar", FILES / "t3-sonar.py")
sonar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sonar)


class CubeGate(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(tempfile.TemporaryDirectory())))
        self.enterContext(redirect_stdout(io.StringIO()))
        sonar.git("init", "-q", "-b", "main")
        Path("sonar-project.properties").write_text(f"sonar.projectKey={sonar.CUBE}\n")
        sonar.git("add", ".")
        self.commit("base")
        sonar.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.commit("head")
        self.status = "OK"
        self.issues = ["old"]
        self.deleted = []
        self.enterContext(patch.object(sonar, "api", self.api))
        self.enterContext(patch.object(sonar, "scan", return_value=("analysis", Counter())))

    def commit(self, message):
        sonar.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                  "commit", "--allow-empty", "-qm", message)

    def api(self, endpoint, **params):
        if endpoint == "qualitygates/get_by_project":
            return {"qualityGate": {"name": "Sonar way"}}
        if endpoint == "qualityprofiles/search":
            return {"profiles": [{"language": "ts", "key": "profile"}]}
        if endpoint == "projects/create":
            self.project = params["project"]
            self.assertTrue(self.project.startswith("t3-cube-pr-"))
            self.assertEqual(params["visibility"], "private")
            self.baseline = True
            return {}
        if endpoint == "projects/delete":
            self.deleted.append(params["project"])
            return {}
        if endpoint == "qualitygates/project_status":
            self.assertEqual(params["analysisId"], "analysis")
            self.baseline = False
            return {"projectStatus": {"status": self.status, "conditions": [],
                                      "period": {"parameter": "base"}}}
        if endpoint == "issues/search":
            keys = ["old"] if self.baseline else self.issues
            return {"paging": {"total": len(keys)}, "issues": [
                {"key": k, "component": self.project + ":file", "severity": "MINOR",
                 "rule": "ts:rule", "message": "warning"} for k in keys]}
        if endpoint == "hotspots/search":
            return {"paging": {"total": 0}, "hotspots": []}
        self.fail(endpoint)

    def check(self):
        return sonar.check(argparse.Namespace(base="origin/main", lcov=None, go_cover=None))

    def push_allowed(self):
        commit = sonar.git("rev-parse", "HEAD")
        line = f"HEAD {commit} refs/heads/agent/test {'0' * 40}\n"
        return subprocess.run(["sh", FILES / "t3-sonar-pre-push"], input=line, text=True,
                              capture_output=True).returncode == 0

    def test_pass_only_covers_checked_commit(self):
        self.assertFalse(self.push_allowed())
        self.assertEqual(self.check(), 0)
        self.assertTrue(self.push_allowed())
        self.commit("adjustment")
        self.assertFalse(self.push_allowed())

    def test_base_advance_invalidates_pass(self):
        self.assertEqual(self.check(), 0)
        sonar.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertFalse(self.push_allowed())

    def test_replacing_old_issue_with_minor_warning_fails_even_on_green_gate(self):
        self.issues = ["new"]
        self.assertEqual(self.check(), 1)
        self.assertFalse(self.push_allowed())
        self.assertEqual(self.deleted, [self.project])

    def test_red_or_missing_gate_revokes_previous_pass(self):
        for status in ("ERROR", "NONE"):
            self.status = "OK"
            self.assertEqual(self.check(), 0)
            self.status = status
            self.assertEqual(self.check(), 1)
            self.assertFalse(self.push_allowed())

    def test_new_analysis_warning_blocks_even_with_no_new_issues(self):
        results = [("baseline", Counter(["old"])), ("analysis", Counter(["old", "new"]))]
        with patch.object(sonar, "scan", side_effect=results):
            self.assertEqual(self.check(), 1)
        self.assertFalse(self.push_allowed())

    def test_scanner_failure_cleans_up_private_project(self):
        with patch.object(sonar, "scan", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                self.check()
        self.assertEqual(self.deleted, [self.project])
        self.assertFalse(self.push_allowed())
