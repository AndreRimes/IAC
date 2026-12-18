#!/usr/bin/env python3
"""Read Cube findings or compare committed PR code on SonarQube Community Build."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import uuid

HOST = "https://sonarqube.andrerimes.com"
CUBE = "AndreRimes_Cube_e9592eb6-8c18-4e7f-8123-d1acc9c9da4d"


def token():
    return (Path.home() / ".t3-sonar-token").read_text().strip()


def api(endpoint, *, post=False, **params):
    url = f"{HOST}/api/{endpoint}"
    query = urlencode(params)
    request = Request(url if post else f"{url}?{query}",
                      data=query.encode() if post else None,
                      headers={"Authorization": f"Bearer {token()}", "User-Agent": "t3-sonar/1.0"})
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read() or "{}")


def findings(project):
    # Compare identities, not totals. Fixing an old issue mustn't hide a new one.
    results = {}
    for kind, filters in [
        ("issues", {"components": project, "resolved": "false"}),
        ("hotspots", {"project": project, "status": "TO_REVIEW"}),
    ]:
        page = 1
        while True:
            data = api(f"{kind}/search", p=page, ps=500, **filters)
            for item in data[kind]:
                path = item["component"].removeprefix(project + ":")
                rule = item.get("rule") or item["ruleKey"]
                results[item["key"]] = (
                    f"{path}:{item.get('line', '-')} {item.get('severity', 'HOTSPOT')} "
                    f"{rule} {item['message']}"
                )
            if page * 500 >= data["paging"]["total"]:
                break
            if not data[kind]:
                raise RuntimeError("Incomplete SonarQube search results")
            page += 1
    return results


def gate_name(project):
    return api("qualitygates/get_by_project", project=project)["qualityGate"]["name"]


def profiles(project):
    data = api("qualityprofiles/search", project=project)
    return {profile["language"]: profile["key"] for profile in data["profiles"]}


def report(gate, issues):
    print(f"Quality gate: {gate['status']}")
    for condition in gate["conditions"]:
        if condition["status"] != "OK":
            print(f"{condition['metricKey']} = {condition.get('actualValue', 'unknown')} "
                  f"({condition['comparator']} {condition['errorThreshold']})")
    for message in sorted(issues.values()):
        print(message)


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], text=True, cwd=cwd).strip()


def scan(project, revision, version, folder, coverage=()):
    # Only committed files. No agent .env files, build artifacts or changes to the worktree.
    git("clone", "--quiet", "--shared", "--no-checkout", ".", folder)
    git("checkout", "--quiet", "--detach", revision, cwd=folder)
    # SCM blame would backdate the PR commits to before this freshly scanned baseline.
    subprocess.run([
        "sonar-scanner", f"-Dsonar.projectKey={project}", f"-Dsonar.projectVersion={version}",
        f"-Dsonar.scm.revision={revision}", "-Dsonar.scm.disabled=true",
        f"-Dsonar.host.url={HOST}", *coverage,
    ], cwd=folder, env=dict(os.environ, SONAR_TOKEN=token()), check=True, timeout=600)

    metadata = (folder / ".scannerwork/report-task.txt").read_text()
    task_id = dict(line.split("=", 1) for line in metadata.splitlines())["ceTaskId"]
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        task = api("ce/task", id=task_id, additionalFields="warnings")["task"]
        if task["status"] == "SUCCESS" and task["componentKey"] == project:
            warnings = task["warnings"]
            if len(warnings) != task["warningCount"]:
                raise RuntimeError("Incomplete analysis warnings")
            return task["analysisId"], Counter(w.replace(str(folder), ".") for w in warnings)
        if task["status"] not in ("PENDING", "IN_PROGRESS"):
            raise RuntimeError(f"SonarQube task {task_id}: {task['status']}")
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for SonarQube task {task_id}")


def check(args):
    receipt = Path(git("rev-parse", "--git-path", "t3-sonar-pass"))
    receipt.unlink(missing_ok=True)
    if not args.base.startswith("origin/"):
        raise RuntimeError("Use origin/<PR-base> after git fetch origin")
    base_ref = f"refs/remotes/{args.base}"
    git("check-ref-format", base_ref)
    target = git("rev-parse", "--verify", base_ref)
    head = git("rev-parse", "HEAD")
    base = git("merge-base", target, head)
    coverage = []
    if args.lcov:
        coverage.append(f"-Dsonar.javascript.lcov.reportPaths={args.lcov.resolve(strict=True)}")
    if args.go_cover:
        coverage.append(f"-Dsonar.go.coverage.reportPaths={args.go_cover.resolve(strict=True)}")
    config = "sonar-project.properties"
    if f"sonar.projectKey={CUBE}" not in git("show", f"{base}:{config}").splitlines():
        raise RuntimeError("Expected Cube's scanner configuration on the PR base")
    if git("diff", "--name-only", base, head, "--", config):
        raise RuntimeError("Scanner configuration changed. Review the analysis scope separately.")

    project = "t3-cube-pr-" + uuid.uuid4().hex
    gate = gate_name(CUBE)
    print(f"Cube {base}..{head} | {gate} | {project}", flush=True)
    api("projects/create", post=True, project=project, name=project,
        visibility="private", newCodeDefinitionType="PREVIOUS_VERSION")
    try:
        if gate_name(project) != gate or profiles(project) != profiles(CUBE):
            raise RuntimeError("Comparison project must use Cube's quality gate and profiles")
        with TemporaryDirectory() as folder:
            _, baseline_warnings = scan(project, base, "base", Path(folder) / "base")
            existing = findings(project)
            analysis, warnings = scan(project, head, "head", Path(folder) / "head", coverage)
        status = api("qualitygates/project_status", analysisId=analysis)["projectStatus"]
        if status.get("period", {}).get("parameter") != "base":
            raise RuntimeError("Missing PR baseline in quality gate result")
        new = {k: v for k, v in findings(project).items() if k not in existing}
        added_warnings = warnings - baseline_warnings
        print(f"HEAD {head} | {gate} | {len(new)} new issues or hotspots | "
              f"{sum(added_warnings.values())} new analysis warnings")
        report(status, new)
        for warning in added_warnings.elements():
            print(f"Analysis warning: {warning}")
        if status["status"] != "OK" or new or added_warnings:
            return 1
    finally:
        api("projects/delete", post=True, project=project)
    if git("rev-parse", "HEAD") != head or git("rev-parse", base_ref) != target:
        raise RuntimeError("HEAD or PR base changed during analysis. Run the check again.")
    receipt.write_text(f"{head} {target} {base_ref}\n")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="show the latest Cube main gate")
    commands.add_parser("issues", help="list unresolved Cube main issues and hotspots")
    compare = commands.add_parser("check", help="compare HEAD against the merge base")
    compare.add_argument("base", help="origin/<PR-base>")
    compare.add_argument("--lcov", type=Path, help="fresh Vitest LCOV report for HEAD")
    compare.add_argument("--go-cover", type=Path, help="fresh Go coverage profile for HEAD")
    args = parser.parse_args()
    if args.command == "check":
        return check(args)
    if args.command == "issues":
        for message in sorted(findings(CUBE).values()):
            print(message)
        return 0
    print(f"{HOST}/dashboard?id={CUBE} | {gate_name(CUBE)}")
    gate = api("qualitygates/project_status", projectKey=CUBE)["projectStatus"]
    report(gate, {})
    return 0 if gate["status"] == "OK" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"SonarQube check incomplete: {error}")
