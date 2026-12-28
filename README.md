# Andre Rimes's IAC for HomeLab

Single-node bare-metal Kubernetes homelab, provisioned by Ansible and reconciled by ArgoCD.

Ansible builds the node and installs the things ArgoCD itself depends on. Everything
above that layer lives in git and is synced by ArgoCD — the cluster is not configured
by hand.

## Layout

| Path | What |
|---|---|
| `ansible/` | Node build: netplan, tailscale, kubeadm + Flannel, ingress-nginx, cloudflared, sealed-secrets, argocd |
| `kubernetes/apps/` | Workload manifests, one Kustomize directory per app |
| `kubernetes/platform/argocd/` | The `AppProject`, the root app-of-apps, and one `Application` per workload under `apps/` |
| `kubernetes/platform/ingress-nginx/` | The `global-ingress` and its `ExternalName` shims |
| `kubernetes/platform/monitoring/` | Grafana/Prometheus values, Infrastructure dashboard, and namespace disk collector |

The [Infrastructure dashboard](https://grafana.andrerimes.com) shows cluster headroom
and namespace CPU, RAM and disk usage. See the [monitoring guide](kubernetes/platform/monitoring/README.md)
for metric definitions, validation and safe adoption/rollback instructions.

## Cube software pipeline on T3

The agents follow the [software-pipeline skill](ansible/roles/t3code/files/skills/software-pipeline/SKILL.md).
Two commands do the steps that need no model:

- [`t3-check`](ansible/roles/t3code/files/t3-check) runs build, lint, types and tests.
  `t3-check --push origin/main` adds the mutation and SonarQube gates.
- [`t3-evidence`](ansible/roles/t3code/files/t3-evidence) publishes the Tester's screenshots
  on a `pipeline-evidence/<task>` branch of Cube, which can be deleted after the merge.

The Tester uses `playwright-cli` with Google Chrome. The `t3code_tester` tag installs both,
and `t3code_skills` updates the skills and commands. Run the offline tests with
`python3 ansible/roles/t3code/tests/test_pipeline_scripts.py`.

## Cube PR checks on T3

The homelab agents share the [SonarQube command](ansible/roles/t3code/files/t3-sonar.py).
From a Cube worktree, use `t3-sonar status` for the main gate and `t3-sonar issues`
for unresolved findings. For a PR into main, run the following after committing.

```sh
git fetch origin
t3-sonar check origin/main
```

Use the actual PR target. Include fresh test reports for the checked commit with
`--lcov /path/to/lcov.info` and `--go-cover /path/to/cover.out` where applicable.
Run tests separately to generate coverage. Without reports SonarQube
can count executable lines as uncovered.

GitHub Actions scans PRs targeting main directly in Cube using the
[Community Branch Plugin](https://github.com/mc1arke/sonarqube-community-branch-plugin).
When upgrading [SonarQube](kubernetes/apps/sonarqube/sonarqube.yaml), match the
plugin's major and minor versions to the server. Keep the extensions PVC
unmounted so the bundled plugin stays visible.

Each local `t3-sonar check` runs one PR analysis of committed HEAD in Cube.
Use a named source branch. The target must have a SonarQube analysis at the
fetched revision. The scanner uses a clean clone, with Git history and the
fetched target ref, and rejects changes to the scanner properties.

A stable `t3-…` PR key per source and target pair works before the first push
and keeps local results separate from GitHub's numbered PRs. The CLI prints
the result URL. Local results are visible to Cube users and follow SonarQube
PR retention. The plugin attempts GitHub decoration even for local scans.
An unpublished SHA returns HTTP 422 in the server log after analysis.
GitHub Actions publishes the numbered PR result after push.

`t3-sonar mutation origin/main` runs the mutation gate in the committed,
clean worktree: Stryker on changed Cube lines and Gremlins on changed worker
lines, both at 80%, against the merge base. It rejects changes to the mutation
config and passes without running when the base has no Stryker config.

Only an OK PR gate with no unresolved PR issues, analysis warnings or
unreviewed PR hotspots, plus a passing mutation gate, allows a push. Existing
main issues do not block it.
The [hook](ansible/roles/t3code/files/t3-sonar-pre-push) checks the destination
branch, pushed commit and locally fetched target against the last successful
run of both checks in that worktree. It covers `agent/*` branches pushed from the managed
Cube clone. Other clones and GitHub branch protections are unaffected.

### Provisioning and rotation

- The dedicated non-admin `t3-sonar` account needs Browse and Execute Analysis
  on Cube. It no longer needs permission to create or administer projects.
- Supply a **user token** as `vault_t3_sonar_token` in encrypted Ansible Vault
  or provision `~t3/.t3-sonar-token` directly as `t3`, mode 0600. An empty
  variable preserves the installed file. Keep the GitHub analysis token separate.
- Apply the role with `ansible-playbook -i ansible/inventory.ini ansible/playbook.yml --tags t3code_skills --ask-vault-pass`.
  The narrower `t3code_sonar` tag installs only the CLI, Gremlins, credential and hook.
  Verify with `sudo -iu t3 t3-sonar status` and a worktree check before retiring
  a previous credential.

Run offline tests with `python3 -B -m unittest discover -s ansible/roles/t3code/tests`
on Python 3.11 or newer.
