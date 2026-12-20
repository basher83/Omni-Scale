---
type: operational workflow
title: Machine classes, templates and safe cluster changes
description: How Omni cluster templates reference Proxmox machine classes, and how to validate, preview, scale and roll out substrate changes safely. Covers production placement, Talos node contracts and live Hub compatibility gates.
tags: [omni, provisioning, proxmox, talos, cluster-changes]
verified:
  - by: openwiki/0.9.0
    at: 2026-12-20T15:11:11.206Z
sources:
  - id: openwiki-source-89ef342717cb8e187e3d6697
    resource: repo://.agents/skills/omni-talos/references/provider-setup.md
  - id: openwiki-source-9de29a925e4d5e9aef366b1b
    resource: repo://.agents/skills/omni-update-rollout/SKILL.md
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-4d1645cb6317345817452838
    resource: repo://.pre-commit-config.yaml
  - id: openwiki-source-6fc75f636d0ac5ae33f22043
    resource: repo://clusters/patches/examples/gpu-worker.yaml
  - id: openwiki-source-d3cba2290d494077f7f1ce41
    resource: repo://clusters/README.md
  - id: openwiki-source-c1041c318b986e07adf80e3b
    resource: repo://clusters/talos-prod-01.yaml
  - id: openwiki-source-5e30a0f9a41a9ce834d07e62
    resource: repo://clusters/test/test-cluster.yaml
  - id: openwiki-source-b7b85158fefb9a43f4887ead
    resource: repo://docs/OPERATIONS.md
  - id: openwiki-source-44bec1498fb70b6b27280d2b
    resource: repo://docs/references/providerdata-fields.md
  - id: openwiki-source-445499244caab790e3988960
    resource: repo://docs/TROUBLESHOOTING.md
  - id: openwiki-source-8eb804b8a4951597b858aa45
    resource: repo://machine-classes/matrix-control-plane.yaml
  - id: openwiki-source-3d536b8be2c77bf98d95de46
    resource: repo://machine-classes/matrix-worker-foxtrot.yaml
  - id: openwiki-source-c651170ab1f03ae2d37f2102
    resource: repo://machine-classes/matrix-worker-golf.yaml
  - id: openwiki-source-36919a9b9983d37c080f7b0a
    resource: repo://machine-classes/matrix-worker-hotel.yaml
  - id: openwiki-source-56977d6cc5e62805a883aac6
    resource: repo://machine-classes/README.md
  - id: openwiki-source-72b5d686f860ea86c8592080
    resource: repo://mise.toml
  - id: openwiki-source-455c7f12dc1bc2d4498fc94c
    resource: repo://proxmox-provider/compose.yml
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-cc2828785988d51226a4241e
    resource: repo://renovate.json
generated: { by: "openwiki/0.9.0", at: "2026-12-20T15:11:11.206Z" }
---

# Machine classes, templates and safe cluster changes

This repository owns the **Talos substrate**, not the applications installed on it. A cluster change crosses two distinct desired-state resources: machine classes describe provisioned VMs; cluster templates describe cluster membership, versions, extensions and Talos configuration. Applying one is not a substitute for reconciling the other.

See [Substrate architecture](../architecture/substrate.md) for the wider system and [GitOps handoff](../integrations/gitops-handoff.md) for post-bootstrap ownership.

## Resource and provisioning model

[Cluster templates](../../clusters/README.md) are multi-document YAML:

- `kind: Cluster` owns the cluster name, labels, Kubernetes/Talos versions and cluster-wide patches.
- Exactly one `kind: ControlPlane` describes the control-plane set.
- Multiple `kind: Workers` documents can describe independently named worker sets. Names must be unique; the default is `workers`.
- Each set can reference `machineClass.name` and `machineClass.size`, or list explicit machine UUIDs under `machines`; these alternatives are mutually exclusive. The template reference also documents `unlimited` worker size and optional rolling update/delete strategies. Those are capabilities, not settings enabled in the checked-in production template.

A machine-class reference resolves to the resource's `metadata.id`. The current classes are `MachineClasses.omni.sidero.dev` resources in namespace `default`, with empty `matchlabels` and an `autoprovision` specification. Their `providerid: matrix-cluster` matches the provider's default `--id`; `providerdata: |` embeds a second YAML document **as a string**, containing the provider-specific VM parameters.

```mermaid
flowchart TD
  Template["Cluster template: ControlPlane and Workers"] --> Ref["machineClass.name and size"]
  Ref --> MC["MachineClass metadata.id"]
  MC --> AP["spec.autoprovision"]
  AP --> ID["providerid: matrix-cluster"]
  AP --> Data["providerdata: embedded YAML string"]
  ID --> Provider["Proxmox infrastructure provider"]
  Data --> Provider
  Provider --> VM["Proxmox VM with Talos"]
  VM --> Link["SideroLink registration with Omni"]
  Link --> Managed["Omni-managed cluster machines"]
```
*Provisioning flows from a template's class reference through provider selection and VM parameters to Talos registration.*

The provider is a separately deployed service, not code implemented in these YAML files. In [provider Compose](../../proxmox-provider/compose.yml), the application shares the `worker-tailscale` network namespace and waits for that sidecar's health check. The Tailscale image is digest-pinned, but the provider application still references `ghcr.io/siderolabs/omni-infra-provider-proxmox:local-fix`. That sidecar pin neither pins the provider application nor establishes its live Omni API compatibility.

Registration also depends on boot-time network reachability: this deployment documents same-L2 provider/VM placement and LAN-resolvable Omni DNS for VMs that are not yet on Tailscale. A successful template validation does not prove that boot path works. See [Troubleshooting](../operations/troubleshooting.md).

## Checked-in production versus minimal test fixture

Use actual manifests rather than README examples as desired state:

| Property | Production: `clusters/talos-prod-01.yaml` | Minimal fixture: `clusters/test/test-cluster.yaml` |
|---|---|---|
| Cluster | `talos-prod-01`, label `environment: production` | `test-cluster` |
| Kubernetes / Talos | `v1.36.2` / `v1.14.7` | `v1.35.0` / `v1.12.0` |
| Control planes | Three from `matrix-control-plane` | One from `matrix-control-plane` |
| Workers | Three named sets, one machine each | Default worker set from `matrix-worker-hotel`, size `0` |
| Network patches | Default CNI set to `none`, kube-proxy disabled | No cluster patches |
| Extensions and worker mounts | Explicitly configured | None declared |

Production now requests Talos `v1.14.7`; Kubernetes remains `v1.36.2`. These are checked-in pins, **not a statement about the running cluster or Hub support**. Updated README examples and commit messages are not live rollout evidence. The test directory contains an infrastructure fixture, not unit tests. Syncing it is a real provisioning action: it can create a control-plane VM even though its worker count is zero. It is not a miniature production-equivalence test because it omits the production CNI, extensions, topology and storage patches.

Production defines these VM and placement contracts:

| Class / set | VM sizing | Storage selector | Placement |
|---|---|---|---|
| `matrix-control-plane` | 4 cores, 1 socket, 8192 MB, 40 GB | `name == "local-lvm"` | No `node` pin |
| `matrix-worker-foxtrot` / `worker-foxtrot` | 8 cores, 1 socket, 16384 MB, 100 GB | `name == "vm_ssd"` | `node: foxtrot` |
| `matrix-worker-golf` / `worker-golf` | Same worker sizing | `name == "vm_ssd"` | `node: golf` |
| `matrix-worker-hotel` / `worker-hotel` | Same worker sizing | `name == "vm_ssd"` | `node: hotel` |

Control planes use local NVMe-backed `local-lvm` for etcd latency; workers use Ceph RBD `vm_ssd`. The production file's introductory comment says “on CEPH storage,” but the machine-class bodies make the control-plane exception explicit. All four classes use `vmbr0`, `cpu_type: host`, `machine_type: q35`, disabled ballooning, SSD emulation, discard, `disk_cache: none`, an IO thread and `disk_aio: io_uring`.

**Three control planes do not establish three-host placement.** The current single control-plane set uses one unpinned class. The machine-class README records that provider placement put all control planes on one node. This is a recorded deployment observation, not a permanent scheduling guarantee. Adding three `ControlPlane` documents to request one class per host is invalid: the template must contain exactly one. The limitation prevents this per-host-set pattern; it does not imply that the provider's `node` field cannot pin an entire shared class to one host.

For worker scaling, increase the intended named set's `machineClass.size`, then validate, diff and sync. Increasing `worker-golf`, for example, provisions against the Golf-pinned class; it does not create a new balanced set across all three hosts. Treat count reductions as removal changes, not harmless edits. Review any rolling strategy explicitly; the README's strategy examples are not active production policy.

## Provider fields and Talos node contracts

### Storage selectors are expressions, not objects

`storage_selector` is a **string CEL expression** inside the embedded provider data:

```yaml
providerdata: |
  cores: 8
  sockets: 1
  memory: 16384
  disk_size: 100
  network_bridge: vmbr0
  storage_selector: name == "vm_ssd"
  node: golf
```

This is an abbreviated example, not a full replacement class. Validate both YAML layers: the outer MachineClass resource and the YAML contained in its `providerdata` string, including field types from the provider-data reference. A generic YAML syntax check can accept the outer document while leaving the string's contents unchecked; `mise run validate:omni` validates cluster templates, not machine-class provider data. Neither check proves that Proxmox has the requested bridge, storage or node.

Use storage `name` comparisons; the repository warns against `type == "rbd"` because `type` conflicts with CEL handling. Verify actual pool names with `pvesh get /storage` on Proxmox when provisioning fails. Consult the [provider-data reference](../../docs/references/providerdata-fields.md) for additional disks, NICs, VLANs, PCI mappings and advanced compute options. Those fields extend provisioning; listing them in reference examples does not activate them in current classes.

### Extensions, labels and Longhorn

Production declares `siderolabs/iscsi-tools`, `siderolabs/nfsd` and `siderolabs/util-linux-tools` on the control-plane set and every worker set. Availability must be checked for a target Talos release before upgrades; do not assume an extension name is enough to make a version supported.

Each worker set sets `topology.kubernetes.io/zone` to its pinned host name: `foxtrot`, `golf` or `hotel`. The `node-role.kubernetes.io/worker` label is deliberately commented out with a NodeRestriction warning. Do not copy README role-label examples into kubelet-managed `machine.nodeLabels` without checking admission constraints.

Every production worker also receives this kubelet bind mount:

```yaml
extraMounts:
  - destination: /var/lib/longhorn
    type: bind
    source: /var/local/longhorn
    options:
      - bind
      - rshared
      - rw
```

That worker-only `/var/local/longhorn` → `/var/lib/longhorn` mount is the substrate's Longhorn contract. Longhorn Helm configuration, StorageClasses, backup targets, RecurringJobs and restore procedures belong to [mothership-gitops](https://github.com/basher83/mothership-gitops), not to these templates.

The GPU examples in the cluster README and [GPU patch](../../clusters/patches/examples/gpu-worker.yaml) are **examples, not active production configuration**. Neither checked-in template references the patch. It includes example network addresses and a GPU role label; review both networking and NodeRestriction before adapting it.

## Safe command boundaries

Run commands from the repository root. [mise.toml](../../mise.toml) pins `omnictl` to `1.15.1` for the repository toolchain. That client pin does not establish live Hub compatibility or authorize a rollout. Obtain an Omni configuration and verify the intended context before any authenticated operation (`omnictl config contexts`; `omnictl get clusters` triggers the documented OIDC flow). See the [operations guide](../../docs/OPERATIONS.md).

| Stage | Commands | What it establishes |
|---|---|---|
| Offline validation | `mise run validate:omni` | Runs `omnictl cluster template validate` on both checked-in templates. Does not authenticate or establish live compatibility, placement or health. |
| Authenticated inspection | `omnictl cluster template diff -f clusters/talos-prod-01.yaml` and `omnictl cluster template status -f clusters/talos-prod-01.yaml` | Preview differences and inspect template state against Omni. |
| Mutating class apply | `omnictl apply -f machine-classes/matrix-control-plane.yaml` | Writes the machine-class resource; repeat for the intended worker class files. Verify with `omnictl get machineclasses`. |
| Mutating reconciliation | `omnictl cluster template sync -v -f clusters/talos-prod-01.yaml` | Creates or changes cluster resources from the template; also the documented path for count changes. |
| Destructive deletion | `omnictl cluster template delete -f clusters/talos-prod-01.yaml` | Deletes cluster resources. Not validation, a reset step, or an ordinary upgrade command. |

Apply referenced classes before provisioning a cluster. Commit and push template desired state to main before syncing, including topology, patch and extension changes. Review both class changes and template diffs; a template reference alone does not show all embedded provider parameters. Do not treat a class edit as proof that existing VMs were resized or moved—verify the observed result in Omni and Proxmox. Watch `omnictl get machines -w`, inspect `omnictl get infraproviders`, and use provider logs when machines fail to appear.

The [pre-commit configuration](../../.pre-commit-config.yaml) runs `mise run validate:omni` when a YAML file under `clusters/` matches the hook. With `pass_filenames: false`, the hook does not validate only the changed file: the task explicitly validates both `clusters/talos-prod-01.yaml` and `clusters/test/test-cluster.yaml`. The separate `check-yaml` hook allows multi-document YAML; it is not a replacement for Omni template validation or a check of embedded provider data.

`mise run check` runs `pre-commit run --all-files`. [CI](../../.github/workflows/ci.yml) installs `omnictl` through mise alongside the quality-gate tools and runs that same command on pull requests and pushes to main. For broader quality checks, see [Validation](../testing/validation.md). Offline success is one gate, not permission to mutate production.

## Version rollout: Hub gate, Talos, health, Kubernetes

The [recorded rollout procedure](../../.agents/skills/omni-update-rollout/SKILL.md) owns the executable workflow; the outline here explains its ordering and safety gates. It explicitly makes the live backend authoritative: **Omni Hub gates Talos; Talos gates Kubernetes**. A version edit or Renovate PR title is not sufficient evidence of compatibility. [Renovate](../../renovate.json) discovers nested `talos.version` and `kubernetes.version` fields in cluster YAML through custom regex managers using GitHub releases; that discovery is not a live Hub compatibility check.

```mermaid
flowchart TD
  Gate["Query live Hub version support"] --> Supported{"Targets supported?"}
  Supported -->|No| Hub["Upgrade Hub using the owning skill"]
  Hub --> Gate
  Supported -->|Yes| Preflight["Check release notes, extensions, backups and health"]
  Preflight --> TalosCommit["Validate Talos-only edit and push commit to main"]
  TalosCommit --> TalosSync["Sync Talos and verify every machine version"]
  TalosSync --> Health{"Node, Cilium and Longhorn gates pass?"}
  Health -->|No| Stop["Stop and investigate"]
  Health -->|Yes| KubeCommit["Validate Kubernetes-only edit and push separate commit"]
  KubeCommit --> KubeSync["Separate sync and verify every node version"]
  KubeSync --> FinalHealth{"Health gates pass again?"}
  FinalHealth -->|No| Stop
  FinalHealth -->|Yes| Close["Record applied state and update affected pins"]
```
*Version rollout separates Talos and Kubernetes reconciliation with live compatibility and health gates.*

1. **Triage dependencies.** Keep the `omnictl` pin matched to the Hub. Record the deployed **provider application** digest, upstream revision and proposed provider/Omni API requirements using the read-only inspection in [Provider setup](../../.agents/skills/omni-talos/references/provider-setup.md). Do not substitute the Tailscale sidecar digest for provider provenance. The checked-in `local-fix` application reference is historical desired state requiring reconciliation with the verified deployed image before redeployment, not an evergreen workaround or proof of compatibility. Do not blindly redeploy it over the running stack.
2. **Query the live compatibility gate:**

   ```bash
   omnictl get sysversion -o jsonpath='{.spec.backendversion}'
   omnictl get talosversions -o jsonpath='{.metadata.id}' | grep '^<target-talos>'
   omnictl get talosversion <target-talos> -o yaml | grep '<target-k8s>'
   ```

   If versions are absent, upgrade the Hub using [Hub lifecycle](../operations/hub-lifecycle.md), then repeat the gate. Do not repeatedly retry a rejected sync.
3. **Preflight.** Read target Talos release notes for config, CNI and extension changes. Check each template extension with `omnictl get talosextensions <ver> -o yaml`. Inspect `omnictl get etcdbackupstatus`; if empty, the procedure requires operator acknowledgment before a control-plane change. Start only from `omnictl cluster status <cluster>` reporting `RUNNING Ready` with healthy machines. Check live provider health with `omnictl get infraprovidercombinedstatus matrix-cluster` and `omnictl get infraproviderhealthstatus matrix-cluster`; provider registration or a healthy Tailscale sidecar alone is insufficient.
4. **Talos half.** Edit only `talos.version`, validate, commit and push desired state to main **before** sync. Poll cluster status, but verify every machine's Talos version using `omnictl get machinestatus -o json`; the aggregate Ready line can race the next phase.
5. **Health gate.** Require all nodes Ready, Cilium MTU `1450`, the Cilium DaemonSet fully ready, and zero degraded Longhorn volumes. Rebuilds after reboots may take time; wait and inspect rebuild progress rather than proceeding while degraded.
6. **Kubernetes half.** Change only `kubernetes.version` in its own commit and sync. The procedure describes staged control-plane components followed by kubelets, without node reboots. Confirm every node reports the target Kubernetes version and repeat the health checks.
7. **Close out.** Record what was applied and update other affected pins or operational instructions in the same session.

Stop on a failed health gate. The local operational doctrine is to investigate a wedged node and destroy/recreate it from spec rather than migrate or hand-patch it. Historical repository warnings about migration and SideroLink identity motivate that policy; they should not be read as an unqualified upstream guarantee that every Talos/Proxmox migration necessarily fails.
