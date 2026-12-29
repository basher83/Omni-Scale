# Scripts

Automation scripts for Omni-Scale infrastructure management.

## read-live-provider.py

Prints what the live provider stack in CT 200 runs, to compare with
`proxmox-provider/`. It changes nothing and writes nothing on Foxtrot:

```bash
tailscale ssh root@foxtrot python3 - < scripts/read-live-provider.py
```

The live files hold credentials in plain text. The script prints only whether a
value is a variable, empty or a literal, so use it instead of `docker inspect` or
`docker compose config`, which print them.

## disaster-recovery.sh

Automated cluster destruction and recreation from declarative specs. After the
initial confirmation, the DR drill runs unattended unless the Infisical
bootstrap secret is missing (see *Secret creation* below).

### Usage

Run the guarded mise task from the repository root:

```bash
mise run disaster-recovery
```

The script prints its resolved inputs and requires typing `yes` before it deletes
anything. Direct execution remains available for debugging:

```bash
./scripts/disaster-recovery.sh
```

### Prerequisites

- `omnictl` authenticated
- `kubectl` available
- `jq` installed
- Tailscale SSH access as root to Foxtrot, Golf, and Hotel
- Infisical credentials available (for secret recreation)
- Cluster template exists at configured path

### Phases

| Phase | Action | Timeout |
|-------|--------|---------|
| 3 | Delete cluster, wait for VM cleanup across all Proxmox hosts | 10 min |
| 4 | Apply cluster template, wait for all machines running | 20 min |
| 5a | Wait for Kubernetes API availability | 10 min |
| 5b | Wait for all nodes Ready | 10 min |
| 6a | Apply GitOps bootstrap, wait for ArgoCD available | 5 min |
| 6b | Wait for all apps Synced/Healthy (except argocd-ha) | 20 min |

Total expected runtime: 30-45 minutes.

### Interactive Points

**Start confirmation:** Script requires typing `yes` to proceed. This is the
only interactive prompt under normal operation.

**Secret creation (conditional):** If `universal-auth-credentials` secret
doesn't exist in the `external-secrets` namespace, the script pauses and
provides the command to create it. This is the one secret that cannot be
automated because of the Infisical bootstrap chicken-and-egg problem.

### Features

**Poll-based waiting:** Each phase uses `poll_until()` to check a condition every
10 seconds until success or timeout. No human judgment is required mid-run.

**Failure diagnostics:** On timeout, each phase runs diagnostic commands and
reports what's stuck:

- VM cleanup: Lists remaining VMs per Proxmox host
- Machine provisioning: Shows machine phases + provider logs
- Node health: Describes node conditions
- App sync: Lists apps with sync/health status

**Multi-host VM monitoring:** Checks for Talos VMs across Foxtrot, Golf, and
Hotel—all Matrix cluster hosts—not just a single node.

**Phase gating:** Each phase must complete successfully before the next begins.
Failure exits immediately with diagnostics.

**Timing summary:** Final output shows cumulative time per phase and total runtime.

### Configuration

Paths are resolved from the script's repository location. Deployment-specific
values can be overridden without editing the script:

```bash
CLUSTER_NAME=talos-prod-01 \
CLUSTER_TEMPLATE=/path/to/cluster.yaml \
GITOPS_BOOTSTRAP=/path/to/bootstrap.yaml \
EXPECTED_MACHINES=6 \
PROVIDER_CTL=/path/to/provider-ctl.py \
  mise run disaster-recovery
```

Timeouts remain configured near the top of the script.

### Post-Recovery

After script completes:

1. All nodes should be Ready

2. All ArgoCD apps should be Synced/Healthy (except argocd-ha)

3. ArgoCD HA requires manual sync if desired:

   ```bash
   argocd app sync argocd-ha
   ```

### Failure Scenarios

| Symptom | Likely Cause | Check |
|---------|--------------|-------|
| VMs not destroying | Omni/Provider issue | Check Omni console for errors |
| VMs not provisioning | Provider disconnected, key expired | `.agents/skills/omni-talos/scripts/provider-ctl.py --logs 50` |
| Nodes not joining | DNS resolution wrong | Verify split-horizon DNS returns LAN IP |
| Apps not syncing | ESO/Infisical issue | Check ClusterSecretStore health |

## proxmox-vm-optimize.sh

VM disk and GPU optimization for Proxmox. See script header for usage.
