---
type: operational lifecycle
title: Hub upgrades, persistent state and service recovery
description: Safely recover or upgrade the Omni Hub and its Tailscale sidecar while preserving storage, encryption material and tailnet identity. Covers compatibility gates, deployment reconciliation, consistent backups and authenticated recovery verification.
tags: [omni, operations, upgrades, persistence, recovery, tailscale]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-27T15:59:41.157Z
sources:
  - id: openwiki-source-27572a3097a4e31b499bcd91
    resource: repo://.agents/skills/omni-talos/SKILL.md
  - id: openwiki-source-3b90aa37c56bc3969c1e53ef
    resource: repo://.agents/skills/omni-upgrade/SKILL.md
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-b7b85158fefb9a43f4887ead
    resource: repo://docs/OPERATIONS.md
  - id: openwiki-source-72b5d686f860ea86c8592080
    resource: repo://mise.toml
  - id: openwiki-source-b51bf659e7783ebdceecb0ff
    resource: repo://omni/compose.yml
  - id: openwiki-source-445e51c0b92115e6d596c551
    resource: repo://omni/omni.env.example
  - id: openwiki-source-cc2828785988d51226a4241e
    resource: repo://renovate.json
generated: { by: "openwiki/0.11.0", at: "2026-12-27T15:59:41.157Z" }
---

# Hub upgrades, persistent state and service recovery

The executable authority for this procedure is the current [omni-upgrade skill](../../.agents/skills/omni-upgrade/SKILL.md). Re-read it before execution: this page explains the safety model and verification boundaries, not a replacement automation entrypoint. [Operations](../../docs/OPERATIONS.md#L230-L241) delegates Hub upgrades to that skill and cluster rollouts to `omni-update-rollout`.

A Hub upgrade is **not** authorization to upgrade Talos or Kubernetes, replace a tailnet device, or destroy and rebuild a cluster. Hub versions gate the Talos and Kubernetes versions Omni accepts; establish backend support before changing cluster templates. See [cluster changes](../workflows/cluster-changes.md) for that separate workflow.

## Execution contexts and desired state

| Context | Responsibility |
|---|---|
| Workstation | Review release notes, reconcile repository and deployed configuration, transfer approved changes, and run the mise-managed `omnictl` for authenticated checks. |
| `omni-host` VM | Both the upgrade skill and `AGENTS.md` specify `ssh ansible@omni-host` over Tailscale. The skill records `/home/ansible/docker/omni` and deployed `compose.yaml`; `AGENTS.md` uses `~/docker/omni`. Verify permissions and the intended deployment path before mutation. |
| Holly | Underlying Proxmox host, **not** the VM on which to execute this Compose procedure. |
| Provider LXC | Separate provider lifecycle; investigate it if provider connectivity does not return after Hub recovery. |

The skill records `ansible` access as verified on 2026-12-07; that is a repository record, **not a new live-access test by this page**. Some skill commands, and the examples retained below, still use `ssh root@omni-host`. They are not evidence that root access works. Adapt execution to the documented account and verified permissions before running them, especially mutations; there is no longer a blanket account conflict between the skill's Facts section and [AGENTS.md](../../AGENTS.md).

The deployment directory is **not a Git clone** according to the upgrade skill. Editing [repository Compose](../../omni/compose.yml) does not deploy it, and a blind copy can destroy intentional deployment differences. First compare rendered deployed and repository configuration in memory, emitting only relevant non-secret differences. Refresh container IDs, resolved image IDs/digests, mounts, network attachments, health and restart counts; check for concurrent work.

**Ordinary upgrade hops change only `OMNI_IMG_TAG=<tag>@<digest>` in deployed `omni.env`.** The recorded operator decision is to keep a per-hop copy of `omni.env` and leave deployed `compose.yaml` alone. The skill's 2026-12-07 comparison found that rendering main's Compose against deployed environment values matched deployment except for empty `--eula-accept-*` flags. That comparison is historical evidence, not current inventory. Do not turn routine reconciliation into permission to overwrite Compose. Exceptional command changes, including removed flags or restore-time EULA flags, require an explicitly reviewed delta reconciled against deployment before transfer under the deployed filename. Commit, push or merge only within the approved publication scope.

The checked-in image model is now:

- Omni: `ghcr.io/siderolabs/omni:${OMNI_IMG_TAG}` in Compose. The [environment example](../../omni/omni.env.example#L14-L16) pins `OMNI_IMG_TAG=v1.15.2@sha256:5aa5a3ba60a5b558f5470f8c59de449b035cf2f1a12efaf956a119d1d0b8aa8c`.
- Tailscale: `tailscale/tailscale:stable`, **intentionally floating**, with no digest. [Renovate](../../renovate.json) explicitly disables digest pinning for that sidecar and manages Omni's tag and digest in `omni/omni.env.example`.

The workstation `omnictl` pin remains **`1.15.1`** in [mise.toml](../../mise.toml#L26-L26). Neither this pin nor the Hub example proves rollout or client compatibility. Verify the live backend version with the authenticated `sysversion` read below, and independently record the running containers' image IDs and resolved digests before and after each change. Use each container's image ID to look up its repository digest, not the tag alone; the local `stable` tag can move without changing the running container. Compare the running image evidence with the approved references, and select a client that matches the actual backend API and each target hop. The Operations guide's statement that the version is pinned directly in Compose is outdated; Compose reads `OMNI_IMG_TAG`.

Compose requires explicit interpolation input:

```bash
ssh root@omni-host 'cd /home/ansible/docker/omni && \
  docker compose --env-file omni.env -f compose.yaml config --images'
```

The checked-in services do **not** declare `env_file`. `--env-file omni.env` supplies Compose's parse-time interpolation for `${OMNI_IMG_TAG}`, `${TS_AUTHKEY}`, volume paths and command arguments; the file is not named `.env`. The sidecar receives its listed `TS_*` environment through `environment:`, while Omni's settings are rendered into `command:`. Do not print the environment file, unrestricted `docker inspect`, or the full rendered Compose model. Use narrow projections, for example:

```bash
ssh root@omni-host 'docker inspect --format \
  "{{.Name}} imageRef={{.Config.Image}} imageID={{.Image}} status={{.State.Status}} restarts={{.RestartCount}} net={{.HostConfig.NetworkMode}}" \
  omni-tailscale omni'
```

Inspect only the required fields of mounts, health and attachments separately; filter logs before sharing them. Authentication URLs and private keys do not belong in an operations transcript.

## Choose the authorized operation

| Operation | Boundary |
|---|---|
| Recovery without upgrade | Keep approved images and configuration. Before recreating with `--pull never --no-build`, confirm the local reference resolves to the recorded running image. A floating tag may have moved locally. |
| Staged image pull | Download only approved references. Pulling is staging, not proof of deployment or permission to upgrade. |
| Configuration change | Recreate the affected service to apply it. A restart neither pulls images nor applies changed environment. |
| Version upgrade | Check release compatibility and migrate sequentially, verifying each minor step. |
| Fresh tailnet enrollment | Separate identity/credential change. Stop if recovery requires it but approval does not cover it. |

For upgrades, read the [upstream upgrade policy](https://docs.siderolabs.com/omni/self-hosted/upgrading-omni), the **Urgent Upgrade Notes for every traversed minor**, and the target patch notes. One release-note entrypoint is:

```bash
gh api repos/siderolabs/omni/releases/tags/vX.Y.0 --jq .body
```

Compare removed CLI flags with both deployed and checked-in `command:` blocks. Follow the upstream-supported **one-minor-at-a-time** sequence, with health checks at each step; an image being available or a previous successful jump does not establish support for skipping minors. Match the CLI to the target backend; the skill specifically flags the Omni 1.11 API-version change as requiring a client upgrade with the backend.

**Database migrations are not guaranteed reversible. Treat rollback as unavailable and plan to roll forward.** Explicitly present this policy for approval when crossing multiple minors. A saved image and backup do not by themselves establish a supported downgrade path.

### EULA acceptance survives in state, not in environment alone

The skill records EULA acceptance in Omni state on 2026-07-20. Omni >= 1.13 requires accepted EULA state to start; ordinary hops with that state do not need a Compose rewrite. A restore from older state can lose the acceptance and therefore has a different gate.

The checked-in Compose passes `--eula-accept-name` and `--eula-accept-email` from `EULA_ACCEPT_NAME` and `EULA_ACCEPT_EMAIL`. **The skill records deployed `compose.yaml` as not passing those flags.** Check the current deployed command before restoring; setting the environment variables alone does nothing if the flags are absent. For an older-state restore, explicitly reconcile and approve a Compose command change that passes both flags and provide non-empty acceptance values in `omni.env`. Omni 1.13+ also supports an `eulaAccept` config-file field, but that is not the configured mechanism here. Do not silently copy repository Compose as part of a routine image hop to address this exceptional case.

## Protect state before changing containers

The storage names retain historical `ETCD_*` terminology, but current Compose passes `--sqlite-storage-path=${OMNI_SQLITE_PATH}`. The [environment example](../../omni/omni.env.example) places the database at `/_out/etcd/omni.db`, inside `${ETCD_VOLUME_PATH}` mounted at `/_out/etcd`. Determine the **actual deployed backend and bind sources**, not just example defaults.

| Protected material | Why it matters |
|---|---|
| Actual Omni database and storage bind source | Holds Hub state; preserve the existing mounts during recreation. |
| `${ETCD_ENCRYPTION_KEY}` | Mounted read-only at `/omni.asc` and selected by `--private-key-source='file:///omni.asc'`; preserve the required encryption material for full recovery. |
| `./tailscale-state` | Bound at `/var/lib/tailscale`; preserves sidecar identity across container replacement. |
| Deployed Compose, environment, TLS certificate/key and account configuration | Required to reconstruct the intended configuration and access paths; treat recovery copies as sensitive. |

Create a restricted host-local recovery copy of configuration and state before mutation. The skill records deployed `omni.env` and `omni.asc` as mode `600`; preserve those permissions, including for per-hop environment copies. For a running SQLite database, use the **SQLite backup API** rather than treating a raw live database-file copy as a consistent backup. Run an integrity check on the backup and require a successful result. Confirm that the backed-up database is the one selected by the deployed storage configuration.

Stop the sidecar for a consistent archive of its state directory; verify archive contents against the actual bind source. Account for that network interruption in the maintenance plan. Keep encryption material and secret-bearing archives protected, and do not emit their contents while verifying coverage. Never use `down -v`, prune state, remove bind directories, or delete Tailscale state to fix login.

A local recovery copy is not an off-host, tested disaster-recovery procedure. It does not prove successful restore, preserved tailnet registration, or reversibility of migrations. See [disaster recovery](../workflows/disaster-recovery.md) for the separate recovery scope.

### Persistent identity is not registration proof

Keep `TS_STATE_DIR=/var/lib/tailscale` on persistent storage and `TS_AUTH_ONCE=true`. An auth key bootstraps enrollment; expiry of that key does not expire an already authorized device. Tagged devices normally have node-key expiry disabled, but verify the setting after enrollment.

If login fails, inspect only state metadata and structural presence, then compare the saved node ID with tailnet inventory. Saved state does not prove the device remains registered. `TS_AUTH_ONCE` cannot recover a deleted registration. Do not silently replace credentials or identity when fresh enrollment is outside the approved scope.

## Apply in dependency order

```mermaid
flowchart TD
    A["Confirm scope and reconcile deployment"] --> B["Compatibility preflight and protected backups"]
    B --> C["Stage only approved images if authorized"]
    C --> D["Restore or recreate Tailscale sidecar"]
    D --> E{"Sidecar identity and health stable?"}
    E -->|No| F["Stop and diagnose without deleting state"]
    E -->|Yes| G["Recreate Omni against current sidecar"]
    G --> H["Check images and actual network namespaces"]
    H --> I["Verify TLS and authenticated management reads"]
    I --> J{"Provider and clusters healthy?"}
    J -->|No| K["Report incomplete recovery and investigate"]
    J -->|Yes| L["Record evidence and synchronize version facts"]
```

*Lifecycle gates keep sidecar recovery ahead of Omni recreation and require authenticated, system-wide evidence before declaring success.*

1. **Restore the sidecar first** if it changed or was stopped for backup. A backup-only stop can use `docker start omni-tailscale`. To apply approved configuration changes, recreate it:

   ```bash
   ssh root@omni-host 'cd /home/ansible/docker/omni && \
     docker compose --env-file omni.env -f compose.yaml up -d \
       --no-deps --force-recreate --pull never --no-build omni-tailscale'
   ```

2. **Gate Omni changes on sidecar recovery.** Verify `Running`, `Online`, health, expected device identity/tags, and a stable restart count beyond the observed failure interval. Compose has a `tailscale status` healthcheck, but a container merely running is insufficient. Stop here if the gate fails.

3. **Recreate Omni against the current sidecar**, preserving storage and the approved image/command:

   ```bash
   ssh root@omni-host 'cd /home/ansible/docker/omni && \
     docker compose --env-file omni.env -f compose.yaml up -d \
       --no-deps --force-recreate --pull never --no-build omni'
   ```

Omni uses `network_mode: "service:omni-tailscale"`; the sidecar owns the published LAN ports. Compose also declares a healthy-sidecar dependency, but these explicit `--no-deps` operations rely on the manual gate above. When the sidecar container ID changes, restarting Omni alone leaves the old configured namespace target unchanged. Recreate Omni; do not assume a daemon restart or network attachment repair reconnects the existing process.

For the network ownership model, see [substrate](../architecture/substrate.md) and [network and identity](../concepts/network-and-identity.md).

## Prove recovery, not just reachability

First record post-change container and resolved image IDs/digests. Then compare the **actual** `/proc/<pid>/ns/net` identities of both processes. A configured network-mode reference is not proof that live processes share a namespace. For example, on the VM:

```bash
for c in omni-tailscale omni; do
  pid=$(docker inspect --format '{{.State.Pid}}' "$c")
  printf '%s ' "$c"
  readlink "/proc/$pid/ns/net"
done
```

Check interfaces/routes and LAN and tailnet HTTPS with valid TLS. Tailscale supplies network access, **not Omni user authentication**; the skill identifies deployed Omni as Auth0-backed. If authentication is in scope, refresh that fact using filtered deployed configuration rather than assuming the example remains authoritative.

Run authenticated reads from the workstation:

```bash
omnictl get sysversion -o jsonpath='{.spec.backendversion}'
omnictl get talosversions -o jsonpath='{.metadata.id}'
omnictl get infraprovidercombinedstatus matrix-cluster -o json
omnictl get machines
omnictl get clusterstatus
```

Require the intended backend version and expected version support. Inspect combined provider `spec.health`, all machines' `CONNECTED` values, and cluster availability/healthy counts. A stored `InfraProviderStatus` proves registration exists, not live provider connectivity. Neither HTTP 200 nor `running` alone proves recovery. If the CLI key expired, let the operator complete authentication and repeat the reads; mark pending checks and disconnected resources explicitly rather than claiming completion.

### Failure boundaries and closeout

- **Crash loop or unknown flag:** inspect sanitized Omni startup logs. Correct removed flags in repository Compose, then explicitly reconcile and approve the exceptional deployed command delta before re-syncing and re-applying. This is not an ordinary image-only hop; do not alter state to compensate for a command-line incompatibility.
- **UI/API unreachable:** inspect sidecar attachments, interfaces/routes and actual namespaces. Restore only an approved missing attachment; this does not fix Auth0 authentication or reconnect an existing Omni process automatically.
- **Provider remains disconnected:** investigate the separate `omni-provider` LXC lifecycle using the [omni-talos skill](../../.agents/skills/omni-talos/SKILL.md), not destructive Hub changes.

After an upgrade, synchronize the `omnictl` pin, affected environment example fields and documentation naming the old version in the same session. Record sanitized evidence and resulting deployed state in Lab Operations. For symptom-led investigation, continue with [troubleshooting](troubleshooting.md).
