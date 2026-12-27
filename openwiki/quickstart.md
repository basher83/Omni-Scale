---
type: orientation
title: Quickstart and engineering task map
description: Safe local setup and task-based routes for the Omni-managed Talos substrate, separating offline validation, authenticated inspection, and infrastructure changes.
tags: [quickstart, substrate, mise, validation, operations]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-27T15:59:41.157Z
sources:
  - id: openwiki-source-89ef342717cb8e187e3d6697
    resource: repo://.agents/skills/omni-talos/references/provider-setup.md
  - id: openwiki-source-3b90aa37c56bc3969c1e53ef
    resource: repo://.agents/skills/omni-upgrade/SKILL.md
  - id: openwiki-source-6d4b4e707b8d60b6ccfa3425
    resource: repo://.github/workflows/openwiki-update.yml
  - id: openwiki-source-4d1645cb6317345817452838
    resource: repo://.pre-commit-config.yaml
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-d3cba2290d494077f7f1ce41
    resource: repo://clusters/README.md
  - id: openwiki-source-b7b85158fefb9a43f4887ead
    resource: repo://docs/OPERATIONS.md
  - id: openwiki-source-56977d6cc5e62805a883aac6
    resource: repo://machine-classes/README.md
  - id: openwiki-source-72b5d686f860ea86c8592080
    resource: repo://mise.toml
  - id: openwiki-source-b51bf659e7783ebdceecb0ff
    resource: repo://omni/compose.yml
  - id: openwiki-source-445e51c0b92115e6d596c551
    resource: repo://omni/omni.env.example
  - id: openwiki-source-455c7f12dc1bc2d4498fc94c
    resource: repo://proxmox-provider/compose.yml
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-41c698f171093946a252389b
    resource: repo://scripts/disaster-recovery.sh
  - id: openwiki-source-4c56c4085c56a3ab75df5178
    resource: repo://scripts/README.md
generated: { by: "openwiki/0.11.0", at: "2026-12-27T15:59:41.157Z" }
---

# Quickstart and engineering task map

## Know the boundary

As outlined in the [repository README](../README.md#repo-boundary), Omni-Scale owns the self-hosted **Omni Hub**, **Proxmox infrastructure provider**, machine classes, cluster templates, Talos node requirements, and connectivity constraints through the GitOps handoff. Post-bootstrap platform applications and their operations belong to [mothership-gitops](https://github.com/basher83/mothership-gitops), not this repository.

Start with [substrate architecture and ownership](architecture/substrate.md) for the system model. The Hub manages clusters; the provider provisions Proxmox VMs. Administrative Tailscale access does **not** replace boot-time LAN connectivity: the provider must share the Talos VMs' L2 network, and boot-time DNS must resolve Omni to a reachable LAN address. See [network and identity dependencies](concepts/network-and-identity.md).

## Set up locally, without touching infrastructure

From the repository root, with [mise](https://mise.jdx.dev/) installed:

```bash
mise install
mise tasks
mise run validate:omni
```

Review [mise.toml](../mise.toml) before trusting or executing repository configuration. Its **hard minimum** is mise **2026.2.17**; **2026.11.3** is the **soft recommendation**, not the hard requirement. It pins `omnictl` to **1.15.1** and configures creation of a local `.venv`; use its `[tools]` table as the authoritative tool-version inventory. Tool installation can require network access and change local state; it is not a deployment step.

`validate:omni` validates both the production and test cluster templates **offline**, without Omni authentication. It does not prove that a provider, storage selector, network path, or running cluster works.

For the broader local/CI quality gate:

```bash
mise run check
```

This runs `pre-commit run --all-files`: syntax, shell, selected Markdown, workflow, secret-pattern, Renovate, and template checks. The global exclusion skips generated `openwiki/` for every hook. Only `trailing-whitespace` and `end-of-file-fixer` additionally exclude `.github/workflows/openwiki-update.yml`; that workflow remains subject to YAML and actionlint validation. Some hooks can fix local files; review the resulting diff. First-time hook installation may need network access. See [validation and CI](testing/validation.md) for scope and limitations; these checks are not a live infrastructure test.

### Keep generated documentation source-led

`openwiki/` is a generated evidence index; source code and tests are authoritative. Following [AGENTS.md](../AGENTS.md#openwiki), prefer source changes and regeneration over hand edits unless explicitly requested. The [OpenWiki update workflow](../.github/workflows/openwiki-update.yml) can be triggered manually or on its schedule and delegates to the reusable workflow in `basher83/.github@main`. Check the workflow configuration and completed runs before relying on automatic refreshes. See [validation and wiki maintenance](testing/validation.md) for how the update is run.

## Inspect an existing environment separately

Only after obtaining an Omni configuration and completing sign-in using the [operations guide](../docs/OPERATIONS.md):

```bash
omnictl config contexts
omnictl get clusters
omnictl get machineclasses
omnictl get infraproviders
omnictl get machines
omnictl cluster template diff -f clusters/talos-prod-01.yaml
```

These inspect local contexts or remote state rather than apply changes. Confirm the intended context first. `omnictl get clusters` can open a browser for OIDC authentication and cache credentials locally. Template `diff` is a preview against the environment; do not confuse it with offline `validate` or mutating `sync`.

## Choose a task, then follow its runbook

The five owned engineering surfaces are the **Hub** (service and environment configuration), **provider** (VM provisioning service and credentials), **machine classes** (VM sizing, storage selection, and placement), **cluster templates/patches** (versions, node counts, extensions, and Talos configuration), and **scripts** (operational automation, including destructive recovery). Start at the matching source entrypoint rather than treating every change as a cluster-template edit.

| Task | Source entrypoint | Wiki route |
|---|---|---|
| Understand or change the Hub stack | [omni/compose.yml](../omni/compose.yml), [environment example](../omni/omni.env.example) | [Architecture](architecture/substrate.md); [Hub upgrades and persistent state](operations/hub-lifecycle.md) |
| Diagnose or change VM provisioning | [proxmox-provider/compose.yml](../proxmox-provider/compose.yml), [provider config example](../proxmox-provider/config.yaml.example) | [Troubleshooting and provider operations](operations/troubleshooting.md) |
| Change VM sizing, storage selection, or worker placement | [machine-classes/README.md](../machine-classes/README.md) | [Machine classes and safe cluster changes](workflows/cluster-changes.md) |
| Change Talos/Kubernetes versions, node counts, extensions, or patches | [clusters/README.md](../clusters/README.md), [production template](../clusters/talos-prod-01.yaml) | [Cluster changes](workflows/cluster-changes.md); [validation](testing/validation.md) |
| Understand CNI bootstrap and the platform boundary | [cluster substrate contract](../clusters/README.md#longhorn-substrate-contract) | [CNI bootstrap and GitOps handoff](integrations/gitops-handoff.md) |
| Review automation before running it | [scripts/README.md](../scripts/README.md), [recovery script](../scripts/disaster-recovery.sh) | [Disaster recovery and its limits](workflows/disaster-recovery.md) |
| Intentionally deploy a new environment | [deployment guide](../docs/DEPLOYMENT.md) | [Deploy the Hub and provider](workflows/deploy-substrate.md) |
| Change quality gates or refresh generated wiki guidance | [hook configuration](../.pre-commit-config.yaml), [OpenWiki update workflow](../.github/workflows/openwiki-update.yml), [agent guidance](../AGENTS.md) | [Validation, CI, and wiki maintenance](testing/validation.md) |

## Stop before mutations

Deployment and disaster recovery are **not quickstart defaults**. `omnictl apply`, template `sync`/`delete`, Compose lifecycle changes, and recovery scripts belong to the linked workflows, with credentials, target context, and persistent state reviewed first.

Three especially important review gates:

- **Hub images and configuration:** For a fresh deployment, use the [environment example](../omni/omni.env.example) as the starting point for `omni.env`. [Hub Compose](../omni/compose.yml) interpolates `OMNI_IMG_TAG` from the `tag@digest` in the deployment's environment file. Explicitly pass `--env-file omni.env` because this file is not named `.env`. The example records the repository's desired image, not proof of what's running. The Hub's Tailscale sidecar intentionally floats on `tailscale/tailscale:stable`. Follow [Hub lifecycle](operations/hub-lifecycle.md) for image selection, protected state, and verification.
- **Provider image:** the provider sidecar remains digest-qualified, but the provider application still references historical `:local-fix`. Neither this reference nor the sidecar pin resolves provider deployment drift: the provider Compose comments require reconciliation with the verified deployed digest before redeployment. Follow the [provider deployment gates](workflows/deploy-substrate.md) rather than copying the README's old hostname workaround as current deployment advice.
- **Recovery task:** `mise run disaster-recovery` invokes the script that destroys and recreates the target cluster; it is not a health check. It defaults to `talos-prod-01` and requires confirmation. Read the [recovery workflow](workflows/disaster-recovery.md) before considering it.
