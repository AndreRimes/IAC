#!/usr/bin/env python3
"""Read Cube findings, compare committed PR code on SonarQube Community Build, or run the mutation gate."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HOST = "https://sonarqube.andrerimes.com"
CUBE = "AndreRimes_Cube_e9592eb6-8c18-4e7f-8123-d1acc9c9da4d"
STRYKER = "cube/stryker.config.mjs"
MUTATION_SCOPE = [STRYKER, "cube/mutation-testing", "workers/.gremlins.yaml"]
GREMLINS_NO_ELIGIBLE_FILE = 20


def token():
    return (Path.home() / ".t3-sonar-token").read_text().strip()


def api(endpoint, **params):
    url = f"{HOST}/api/{endpoint}"
    query = urlencode(params)
    request = Request(f"{url}?{query}",
                      headers={"Authorization": f"Bearer {token()}", "User-Agent": "t3-sonar/1.0"})
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read() or "{}")


def findings(**scope):
    results = {}
    for kind, filters in [
        ("issues", {"components": CUBE, "resolved": "false"}),
        ("hotspots", {"project": CUBE, "status": "TO_REVIEW"}),
    ]:
        page = 1
        while True:
            data = api(f"{kind}/search", p=page, ps=500, **filters, **scope)
            for item in data[kind]:
                path = item["component"].removeprefix(CUBE + ":")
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


def gate_name():
    return api("qualitygates/get_by_project", project=CUBE)["qualityGate"]["name"]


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


def scan(folder, head, branch, base, target, pr, coverage):
    # Only committed files. The agent clone's local base branch can be stale.
    git("clone", "--quiet", "--shared", "--no-checkout", ".", folder)
    git("checkout", "--quiet", "--detach", head, cwd=folder)
    git("update-ref", f"refs/heads/{base}", target, cwd=folder)
    git("update-ref", f"refs/remotes/origin/{base}", target, cwd=folder)
    subprocess.run([
        "sonar-scanner", f"-Dsonar.projectKey={CUBE}", f"-Dsonar.host.url={HOST}",
        f"-Dsonar.pullrequest.key={pr}", f"-Dsonar.pullrequest.branch={branch}",
        f"-Dsonar.pullrequest.base={base}", f"-Dsonar.scm.revision={head}", *coverage,
    ], cwd=folder, env=dict(os.environ, SONAR_TOKEN=token()), check=True, timeout=600)

    metadata = (folder / ".scannerwork/report-task.txt").read_text()
    task_id = dict(line.split("=", 1) for line in metadata.splitlines())["ceTaskId"]
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        task = api("ce/task", id=task_id, additionalFields="warnings")["task"]
        if task["status"] == "SUCCESS":
            if task["componentKey"] != CUBE or task.get("pullRequest") != pr or not task.get("analysisId"):
                raise RuntimeError("Expected a Cube pull request analysis")
            warnings = task["warnings"]
            if len(warnings) != task["warningCount"]:
                raise RuntimeError("Incomplete analysis warnings")
            return task["analysisId"], warnings
        if task["status"] not in ("PENDING", "IN_PROGRESS"):
            raise RuntimeError(f"SonarQube task {task_id}: {task['status']}")
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for SonarQube task {task_id}")


def pr_refs(base_arg):
    if not base_arg.startswith("origin/"):
        raise RuntimeError("Use origin/<PR-base> after git fetch origin")
    base_ref = f"refs/remotes/{base_arg}"
    git("check-ref-format", base_ref)
    target = git("rev-parse", "--verify", base_ref)
    head = git("rev-parse", "HEAD")
    branch = git("branch", "--show-current")
    base = base_arg.removeprefix("origin/")
    if not branch or branch == base:
        raise RuntimeError("Check out the PR source branch before scanning")
    return base_ref, target, head, branch, base


def write_receipt(receipt, base_ref, target, head, branch):
    if (git("rev-parse", "HEAD") != head or git("rev-parse", base_ref) != target
            or git("branch", "--show-current") != branch):
        raise RuntimeError("HEAD or PR base changed during analysis. Run the check again.")
    receipt.write_text(f"{head} {target} {base_ref} refs/heads/{branch}\n")


def check(args):
    receipt = Path(git("rev-parse", "--git-path", "t3-sonar-pass"))
    receipt.unlink(missing_ok=True)
    base_ref, target, head, branch, base = pr_refs(args.base)
    merge_base = git("merge-base", target, head)
    coverage = []
    if args.lcov:
        coverage.append(f"-Dsonar.javascript.lcov.reportPaths={args.lcov.resolve(strict=True)}")
    if args.go_cover:
        coverage.append(f"-Dsonar.go.coverage.reportPaths={args.go_cover.resolve(strict=True)}")
    config = "sonar-project.properties"
    if f"sonar.projectKey={CUBE}" not in git("show", f"{merge_base}:{config}").splitlines():
        raise RuntimeError("Expected Cube's scanner configuration on the PR base")
    if git("diff", "--name-only", merge_base, head, "--", config):
        raise RuntimeError("Scanner configuration changed. Review the analysis scope separately.")

    # Reserve numeric PR keys for GitHub. First pushes have no GitHub PR yet.
    pr = "t3-" + sha256(f"{branch}\n{base}".encode()).hexdigest()[:24]
    gate = gate_name()
    print(f"Cube {branch} -> {base} | {gate} | {HOST}/dashboard?id={CUBE}&pullRequest={pr}", flush=True)
    analyses = api("project_analyses/search", project=CUBE, branch=base, ps=1)["analyses"]
    if not analyses or analyses[0].get("revision") != target:
        raise RuntimeError(f"Cube must finish analyzing {base} at {target}. Fetch origin and retry.")
    with TemporaryDirectory() as folder:
        analysis, warnings = scan(Path(folder), head, branch, base, target, pr, coverage)
    status = api("qualitygates/project_status", analysisId=analysis)["projectStatus"]
    issues = findings(pullRequest=pr)
    print(f"HEAD {head} | {gate} | {len(issues)} new issues or hotspots | "
          f"{len(warnings)} analysis warnings")
    report(status, issues)
    for warning in warnings:
        print(f"Analysis warning: {warning}")
    if status["status"] != "OK" or issues or warnings:
        return 1
    write_receipt(receipt, base_ref, target, head, branch)
    return 0


def mutation(args):
    receipt = Path(git("rev-parse", "--git-path", "t3-mutation-pass"))
    receipt.unlink(missing_ok=True)
    base_ref, target, head, branch, _ = pr_refs(args.base)
    if git("status", "--porcelain"):
        raise RuntimeError("Commit every change first. The mutation run tests the worktree in place.")
    merge_base = git("merge-base", target, head)
    root = Path(git("rev-parse", "--show-toplevel"))
    if subprocess.run(["git", "cat-file", "-e", f"{merge_base}:{STRYKER}"],
                      stderr=subprocess.DEVNULL).returncode:
        print("The PR base has no mutation gate. Nothing to check.")
    else:
        if git("diff", "--name-only", merge_base, head, "--", *MUTATION_SCOPE):
            raise RuntimeError("Mutation configuration changed. Review the mutation scope separately.")
        env = dict(os.environ, MUTATION_BASE=merge_base)
        if subprocess.run(["pnpm", "test:mutation"], cwd=root / "cube", env=env).returncode:
            return 1
        gremlins = subprocess.run(["gremlins", "unleash", "--diff", merge_base,
                                   "--threshold-efficacy", "80", "--threshold-mutant-coverage", "80"],
                                  cwd=root / "workers", env=env).returncode
        if gremlins not in (0, GREMLINS_NO_ELIGIBLE_FILE):
            return 1
        if git("status", "--porcelain"):
            raise RuntimeError("The mutation run left changes in the worktree. Restore them and run again.")
    write_receipt(receipt, base_ref, target, head, branch)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="show the latest Cube main gate")
    commands.add_parser("issues", help="list unresolved Cube main issues and hotspots")
    compare = commands.add_parser("check", help="analyze committed HEAD as a Cube pull request")
    compare.add_argument("base", help="origin/<PR-base>")
    compare.add_argument("--lcov", type=Path, help="fresh Vitest LCOV report for HEAD")
    compare.add_argument("--go-cover", type=Path, help="fresh Go coverage profile for HEAD")
    mutate = commands.add_parser("mutation", help="run the Stryker and Gremlins gate on committed changes")
    mutate.add_argument("base", help="origin/<PR-base>")
    args = parser.parse_args()
    if args.command == "check":
        return check(args)
    if args.command == "mutation":
        return mutation(args)
    if args.command == "issues":
        for message in sorted(findings().values()):
            print(message)
        return 0
    print(f"{HOST}/dashboard?id={CUBE} | {gate_name()}")
    gate = api("qualitygates/project_status", projectKey=CUBE)["projectStatus"]
    report(gate, {})
    return 0 if gate["status"] == "OK" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"Check incomplete: {error}")
