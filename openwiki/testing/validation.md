---
type: operational-guide
title: Local checks, CI and infrastructure verification
description: The repository's static quality gate, its coverage limits, and safe validation routes for infrastructure changes. Separates offline checks from authenticated inspection, provisioning smoke tests, and destructive recovery.
tags: [testing, validation, infrastructure, ci, safety]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-20T15:11:11.206Z
sources:
  - id: openwiki-source-89ef342717cb8e187e3d6697
    resource: repo://.agents/skills/omni-talos/references/provider-setup.md
  - id: openwiki-source-ad017f103f82227c6212df2f
    resource: repo://.agents/skills/omni-talos/scripts/provider-ctl.py
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-6d4b4e707b8d60b6ccfa3425
    resource: repo://.github/workflows/openwiki-update.yml
  - id: openwiki-source-4d1645cb6317345817452838
    resource: repo://.pre-commit-config.yaml
  - id: openwiki-source-7c354146222295632e28c540
    resource: repo://.rumdl.toml
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-5e30a0f9a41a9ce834d07e62
    resource: repo://clusters/test/test-cluster.yaml
  - id: openwiki-source-04ee1d50038764a2f7f17a47
    resource: repo://machine-classes/test/test-matrix-worker-hotel.yaml
  - id: openwiki-source-72b5d686f860ea86c8592080
    resource: repo://mise.toml
  - id: openwiki-source-b51bf659e7783ebdceecb0ff
    resource: repo://omni/compose.yml
  - id: openwiki-source-445e51c0b92115e6d596c551
    resource: repo://omni/omni.env.example
  - id: openwiki-source-e4891b8801e2039c02ebbee3
    resource: repo://proxmox-provider/.env.example
  - id: openwiki-source-455c7f12dc1bc2d4498fc94c
    resource: repo://proxmox-provider/compose.yml
  - id: openwiki-source-cc2828785988d51226a4241e
    resource: repo://renovate.json
  - id: openwiki-source-41c698f171093946a252389b
    resource: repo://scripts/disaster-recovery.sh
  - id: openwiki-source-d8ed296e7d79fda12b730d4e
    resource: repo://scripts/proxmox-vm-optimize.sh
  - id: openwiki-source-4c56c4085c56a3ab75df5178
    resource: repo://scripts/README.md
generated: { by: "openwiki/0.9.0", at: "2026-12-20T15:11:11.206Z" }
---

# Local checks, CI and infrastructure verification

## What a green check means

The inspected quality gate is **static validation, not an end-to-end infrastructure or disaster-recovery test suite**. `mise run check` runs `pre-commit run --all-files`; CI invokes the same task. It does not deploy Compose services, provision VMs, exercise cluster bootstrap, or run recovery. Offline template success cannot establish DNS resolution, credentials or permissions, provider/version compatibility, resource availability, or bootstrap readiness. Those require separate, explicitly authorized operational verification.

CI runs on pull requests and pushes to `main`, with read-only repository contents permission, an Ubuntu runner, a ten-minute job timeout, and cancellation of earlier runs in the same workflow/ref group. It checks out the repository using SHA-pinned `actions/checkout` v7, installs quality-gate tools through SHA-pinned `jdx/mise-action` v5, then runs the gate. This CI setup is separate from the OpenWiki automation described below. There is no deployment or recovery step in this workflow. See [CI](../../.github/workflows/ci.yml), [tasks](../../mise.toml), and [hooks](../../.pre-commit-config.yaml).

### Clean-runner tool setup

CI's mise-action explicitly installs the following tools, in this order:

```yaml
install_args: >-
  uv
  python
  pre-commit
  shellcheck
  shfmt
  pipx:rumdl
  actionlint
  omnictl
```

The [quality-tool pins in `mise.toml`](../../mise.toml) are uv `0.14.0`, Python `3.14.6`, pre-commit `4.7.0`, ShellCheck `0.12.0`, shfmt `3.15.0`, `pipx:rumdl` `0.4.2`, actionlint `1.7.12`, and omnictl `1.15.1`. Keep **uv and Python explicit before `pipx:rumdl`** when reviewing clean-runner installation dependencies; this is quality-tool installation setup, not a new runtime dependency of Omni or the Proxmox substrate. The action enables caching but saves its cache only outside pull-request runs. [CI setup](../../.github/workflows/ci.yml), [version pins](../../mise.toml)

## Local entrypoints and side effects

Run from the repository root:

```sh
mise run check
# Equivalent hook invocation, with required system tools already available:
pre-commit run --all-files

# Explicitly validate both checked-in cluster templates:
mise run validate:omni
```

Do not describe the complete gate as strictly read-only or network-free:

- mise enables automatic installation, including installation during task execution, and configures creation of `.venv`. Initial setup can download tools; pre-commit can install hook environments.
- `trailing-whitespace` and `end-of-file-fixer` can rewrite files. Inspect `git diff`, stage intended fixes, and rerun the gate.
- `shfmt -d` and `rumdl check` report rather than apply formatting. The separate `mise run markdown-fix` task uses `rumdl fmt .` and **does** modify Markdown.
- `mise run hooks-install` changes local hooks and also installs an Infisical pre-commit hook. `mise run infisical-scan` is a separate task, not an explicit step in the inspected CI gate. The gate's private-key/AWS-credential checks are not a substitute for a full secrets review.

With tools already installed, individual parser/linter invocations can inspect source without infrastructure mutation. That is different from claiming the entire setup and gate are side-effect-free. [Task configuration](../../mise.toml)

## Actual check coverage and limits

`--all-files` means all eligible tracked files, not every file regardless of hook filters. A normal pre-commit invocation without that flag is scoped to staged files. The **global `exclude: ^openwiki/` removes generated wiki paths from every hook**. Separately, only `trailing-whitespace` and `end-of-file-fixer` exclude `^\.github/workflows/openwiki-update\.yml$`, preserving the harness-owned workflow's formatting. That workflow is **still checked by actionlint and check-yaml**. `--all-files` overrides neither these exclusions nor any hook's filename/type filters. [Hook configuration](../../.pre-commit-config.yaml)

The configured filters remain important:

| Check | Scope and behavior | What it does not prove |
|---|---|---|
| YAML parsing | `check-yaml` uses `--allow-multiple-documents` on YAML files, allowing the `---`-separated cluster sections. | Not application/provider schema validation. In particular, `providerdata: |` is a scalar string to the outer YAML parser, not a separately validated provider document. |
| Omni templates | Local hook matches `^clusters/.*\.ya?ml$`, passes no filenames, and invokes `mise run validate:omni`. The task always validates `clusters/talos-prod-01.yaml` and `clusters/test/test-cluster.yaml` using `omnictl cluster template validate -f`. | Offline validation, not sync/provisioning. A new third template is not automatically added to the task, even if it triggers the hook. Machine-class-only changes do not trigger this hook. |
| Shell | Files identified as `shell`: `shellcheck --severity=warning` and `shfmt -d -i 2 -ci`. | No execution, mocked command tests, SSH/API checks, or proof that destructive branches are safe. |
| Python | `check-ast` parses Python files, including Python operational helpers when eligible. | No imports, type checking, unit-test execution, subprocess execution, or remote behavior verification. |
| Workflow lint | `actionlint` on `^\.github/workflows/.*\.ya?ml$`. | No actual GitHub runner, action download, authentication, or deployment exercise. |
| Renovate | Hook from `renovatebot/pre-commit-hooks` at `42.70.2`, with `--strict`. | Configuration validation is not proof that every regex will extract the desired dependency or that an upgrade boots. |
| Markdown | `rumdl check` only on `README.md`, `clusters/README.md`, `machine-classes/README.md`, and `scripts/README.md`. | Not a repository-wide documentation gate. The separate `mise run markdown-lint` uses `rumdl check .`, but still obeys `.rumdl.toml` inclusion settings. |
| General hygiene | Whitespace/EOF fixes, large added files, executable/shebang consistency, private keys, AWS credentials (`--allow-missing-credentials`), JSON, merge conflicts, and symlinks. | Not a comprehensive security audit or runtime test. |

The hook configuration is the authoritative hook filter list; the mise tool versions and hook revisions are independently pinned. Separately, [`.rumdl.toml`](../../.rumdl.toml) enables `respect_gitignore` and includes only the same four README paths. Both `mise run markdown-lint` (`rumdl check .`) and `mise run markdown-fix` (`rumdl fmt .`) remain subject to that configuration: the `.` argument does **not** guarantee repository-wide Markdown coverage. [Hooks](../../.pre-commit-config.yaml), [mise](../../mise.toml)

## Choose the right verification level

| Level | Examples | Safety boundary |
|---|---|---|
| Local static checks | Gate, offline Omni validation, Compose configuration rendering | No intended remote infrastructure changes; setup and formatters may still write locally. |
| Authenticated remote reads | `omnictl get clusters`, `kubectl get nodes`, provider helper `--status` / `--logs` | Requires the correct credentials, target and context; output may contain sensitive operational data. Does not prove provisioning works. |
| Mutating smoke test | Deliberately sync an isolated cluster template, restart a provider, or apply VM settings | Requires approval, capacity, rollback/cleanup plan, and explicit target review. Not part of CI. |
| Destructive rebuild | `mise run disaster-recovery` | Destroys and recreates a cluster and bootstraps GitOps. Never use as a routine lint check. |

The provider helper reaches the provider LXC through Tailscale SSH and `pct exec`, discovers the container by Compose service label (unless overridden), and has a mutating `--restart` operation. Review its host/CT/service overrides before using it. [Provider helper](../../.agents/skills/omni-talos/scripts/provider-ctl.py)

### “Test” files are real provisioning inputs

[`clusters/test/test-cluster.yaml`](../../clusters/test/test-cluster.yaml) defines `test-cluster` with Talos `v1.12.0`, Kubernetes `v1.35.0`, **one** `matrix-control-plane` machine and **zero** `matrix-worker-hotel` workers. Syncing it can provision a control-plane VM; the `test` directory is not a simulation boundary.

[`machine-classes/test/test-matrix-worker-hotel.yaml`](../../machine-classes/test/test-matrix-worker-hotel.yaml) declares the actual `matrix-worker-hotel` ID, using provider `matrix-cluster`, pinned to `hotel`, with 8 cores, 16,384 MB memory, a 100 GB disk, `vmbr0`, and `vm_ssd` storage selection. Its directory does not namespace or isolate that ID. Before any smoke test, review resource IDs and references for collisions and confirm what will be created or updated.

## Change-specific validation routes

Use the local gate for every route, then add the checks appropriate to the risk. These are review recommendations, not additional CI coverage.

### Compose or environment changes

Render the affected stack with the intended environment, without starting it; for example:

```sh
# Run in omni/ with the intended omni.env available:
docker compose --env-file omni.env config --quiet
docker compose --env-file omni.env config --images
# Run in proxmox-provider/ with the intended .env available:
docker compose --env-file .env config --quiet
docker compose --env-file .env config --images
```

`--quiet` validates without printing the rendered configuration; `--images` lists the resolved image references for focused review. Both commands explicitly select the interpolation environment through `--env-file`. The Hub stack has **no service `env_file`**: `omni.env` supplies Compose interpolation for the image, command arguments, mounts and sidecar environment, rather than being loaded wholesale into the Omni container. Use the actual intended environment, not the example placeholders, and check for overriding shell variables. Do not print or publish full expanded configuration or secrets. See the [Hub lifecycle](../operations/hub-lifecycle.md) for upgrade operations.

Review the **complete tag-and-digest reference**, not just the tag:

- Omni uses `ghcr.io/siderolabs/omni:${OMNI_IMG_TAG}`. The checked-in [`omni.env.example`](../../omni/omni.env.example) supplies `v1.14.2@sha256:aac37fed053b1a99646b90c355bea3b8c623ea314477d3e44033ccbd2ca7bdad`; the deployed reference depends on the actual `omni.env` and interpolation environment, not on the example alone.
- The Hub Tailscale sidecar deliberately floats on `tailscale/tailscale:stable`, with no digest. Renovate's `pinDigests: false` exception matches only `tailscale/tailscale` in `omni/compose.yml`.
- The provider Tailscale sidecar remains separately pinned as `tailscale/tailscale:latest@sha256:72c1e19e0aedca96b8533bbb0b4368564410ff20b17e53b804eb6c1f04a31be4`. The Hub-only exception does not unpin it; despite its `latest` label, its digest still selects the artifact.
- The provider application remains `ghcr.io/siderolabs/omni-infra-provider-proxmox:local-fix`, **without a digest pin**. Reconcile this historical reference with the verified deployed digest before redeployment; the Compose comments explicitly warn about this. Follow the [provider image provenance checks](../../.agents/skills/omni-talos/references/provider-setup.md#provider-image), including source revision and provider/Omni API compatibility, rather than treating the provider sidecar's pin as resolution of the application-image warning.

For a digest change, review the repository, tag, digest and target-platform artifact together; a retained tag label alone does not establish the selected image's contents or compatibility. Confirm interpolation, bind mounts, certificates/key paths, host IP/ports, TUN devices/capabilities, advertised endpoints and sidecar dependencies. Both application services share their respective Tailscale sidecar's network namespace via `network_mode: service:…` and depend on `condition: service_healthy`. Both sidecar healthchecks run `tailscale status`; that startup dependency is not an application-readiness or provider-provisioning test.

Rendering and image-reference listing **do not pull or start images**, verify registry availability or platform compatibility, or establish runtime readiness. They also do not test DNS, mounted-file permissions, authentication, or connectivity. The static CI gate does not render these stacks, pull their images or start them either; Compose rendering remains a separate local review step. Keep any registry inspection, authenticated live reads, and approved deployment/smoke test separate from offline checks. See [Omni Compose](../../omni/compose.yml), [provider Compose](../../proxmox-provider/compose.yml), and [substrate deployment](../workflows/deploy-substrate.md).

### Machine classes and embedded providerdata

Check outer YAML **and review/parse the embedded providerdata separately**. Compare fields and types against the [providerdata reference](../../docs/references/providerdata-fields.md) and the actual deployed provider version. Check provider ID, machine-class identity, node, storage selector, bridge, resource capacity and Proxmox permissions through authenticated reads before any apply. Offline cluster-template validation does not exercise provider allocation or interpret real host/storage availability. See [cluster changes](../workflows/cluster-changes.md).

### Template versions and dependency automation

Run `mise run validate:omni` explicitly after version edits, including both production and test templates. Review Talos/Kubernetes compatibility separately; the test template itself notes that Kubernetes `v1.35.0` requires Talos `1.12.0+`. Renovate's custom managers search cluster YAML for nested `talos.version` and `kubernetes.version` values and use GitHub releases. Strict Renovate validation checks configuration, not successful extraction on a changed layout or runtime upgrade compatibility. When adding templates, extend the explicit validation task too. [Renovate configuration](../../renovate.json)

A separate Docker-datasource regex manager extracts `currentValue` and `currentDigest` from `OMNI_IMG_TAG=v…@sha256:…` in `omni/omni.env.example`, tracking `ghcr.io/siderolabs/omni`. If you change that assignment's layout, verify extraction as well as strict configuration validity. Updating the example does not update a host's private `omni.env` or deploy the Hub. Keep the Hub sidecar's file-scoped digest exception distinct from Omni's tag-and-digest tracking and from the provider stack.

### Shell/Python scripts and workflow edits

For scripts, run the applicable AST, ShellCheck and shfmt checks, then separately review target selection, quoting, failure/timeout behavior and mutation boundaries. Do not execute an operational script simply to check syntax. For workflows, run actionlint and the full gate; changes to hooks or mise should be reviewed together with CI's tool-install list.

The optimizer's ShellCheck-oriented fix separates `local status` from `status=$(qm status "$vmid" | awk '{print $2}') || status="unknown"`, so the declaration does not mask the command's exit status. The [scripts README](../../scripts/README.md) also uses blank lines between the numbered Post-Recovery items and an indented fenced command under the third item, within rumdl's configured README scope. These shell and Markdown fixes address **static validation**: passing ShellCheck, shfmt or rumdl does not verify Proxmox behavior or a successful recovery, and upgrading quality-tool dependencies does not add runtime or recovery tests. [Optimizer](../../scripts/proxmox-vm-optimize.sh), [hook filters](../../.pre-commit-config.yaml), [Markdown configuration](../../.rumdl.toml)

`proxmox-vm-optimize.sh` requires `qm` on a Proxmox node, defaults to dry-run, and skips running VMs unless `--include-running` is selected. Review explicit VM selection and generated commands before considering `--apply`; a dry-run is not evidence that `qm set` succeeded or that guest boot works. [Optimization script](../../scripts/proxmox-vm-optimize.sh)

`disaster-recovery.sh` has an interactive `yes` confirmation, but is a **destructive operation**, not a test harness. It deletes the target cluster, syncs its template, waits for the expected machines and Ready nodes, modifies local kubeconfig/context, and applies an external GitOps bootstrap. It requires authenticated Omni/Tailscale access and a manually supplied Infisical secret if absent; its application-health check excludes `argocd-ha`. Static linting cannot establish that any of those dependencies are ready or that workloads/data are recoverable. Use the [recovery workflow](../workflows/disaster-recovery.md), not this page, to plan an authorized rebuild. [Recovery script](../../scripts/disaster-recovery.sh)

## Generated-wiki maintenance

Edit authoritative source code/docs first, then refresh the generated evidence index through the documented maintenance process. [AGENTS.md](../../AGENTS.md) says not to hand-edit generated pages unless explicitly asked, to check configuration and completed runs before trusting automatic updates, and to preserve complete failure output. Do not manually normalize the harness-owned OpenWiki workflow's formatting to satisfy whitespace hooks; those two fixers deliberately exclude it, while YAML/workflow validation remains active.

[OpenWiki Update](../../.github/workflows/openwiki-update.yml) runs manually via `workflow_dispatch` or on Sundays at 09:00 UTC (`0 9 * * 0`), not on every source push. It checks out full history so the updater can diff against its last documented commit, connects to the tailnet, sets up Node.js 26, installs OpenWiki `0.9.0` with Mermaid `11.16.0` and jsdom `29.1.1`, and runs `openwiki code --update --print`. Like CI, this workflow uses SHA-pinned `actions/checkout` v7. Its other actions are also SHA-pinned: `tailscale/github-action` v4, `actions/setup-node` v7, and `peter-evans/create-pull-request` v8. Action digest updates alone do not establish a change to the update or failure-preservation behavior.

```mermaid
flowchart TD
  A["Scheduled or manual update"] --> B["Run OpenWiki with continue-on-error"]
  B --> C["If not cancelled: remove transient state and attempt update PR"]
  C --> D{"OpenWiki outcome failed?"}
  D -->|Yes| E["Propagate failure with exit 1"]
  D -->|No| F["No OpenWiki failure to propagate"]
```
The updater can preserve completed pages in a PR without hiding a failed generation run.

On non-cancelled runs, follow-up steps remove `openwiki/.run.json` and attempt a PR on `openwiki/update`, staging `openwiki`, `AGENTS.md`, the OpenWiki workflow, and `CLAUDE.md` only if present. The PR records the OpenWiki outcome; on failure it intentionally preserves pages completed before the failure. Merging that partial progress carries those completed pages and their per-page baselines into the next run; it does not mark unfinished pages as refreshed. Transient `openwiki/.run.json` is removed rather than committed as a substitute for completed-page state. `continue-on-error: true` allows this preservation attempt; the final failure-propagation step still exits 1 when OpenWiki failed. A partial-progress PR is not evidence that the whole refresh succeeded.

## Before merging or operating

- [ ] Review the diff and unintended formatting changes; rerun the gate after fixes.
- [ ] Run both offline template checks when templates or their assumptions change.
- [ ] Record which authenticated reads were performed, against which target, and what remains unverified.
- [ ] Treat provisioning, service restarts and `--apply` as separate approved operations with cleanup/rollback plans.
- [ ] Never equate a green CI result with live cluster, substrate, or recovery readiness.

For environment setup, start with [Quickstart](../quickstart.md).
