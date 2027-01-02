#!/usr/bin/env python3
"""Print what the live provider stack in CT 200 runs, to compare with proxmox-provider/.

Read-only. Nothing is written on Foxtrot or in the container:

    tailscale ssh root@foxtrot python3 - < .agents/skills/omni-talos/scripts/read-live-provider.py

The live files hold credentials. Commands, environment variables and settings show
only whether a value is a variable, empty or a literal, apart from the few names in
OPEN. A healthcheck shows its program, a mount its paths and type, and any other lxc.*
line except a device its name. A URL loses its query, and one with an @ is hidden whole.
A line that holds a known secret is withheld. That is a value of 8 characters or more
under a name that SECRET matches. Any other secret would show in a path, a file name or
an image label, so read the output before you share it.
Tailscale shows this node only, and an address outside the private ranges only by kind.
"""

import collections
import ipaddress
import json
import re
import shlex
import subprocess

CT = "200"
SECRET = re.compile(r"KEY|TOKEN(?!ID)|SECRET|PASS|AUTH(?!_ONCE)", re.IGNORECASE)
OPEN = {
    "config-file",
    "id",
    "omni-api-endpoint",
    "provider-name",
    "insecure-skip-verify",
    "TS_STATE_DIR",
    "TS_USERSPACE",
    "TS_ACCEPT_DNS",
    "TS_HOSTNAME",
    "TS_AUTH_ONCE",
    "TS_ROUTES",
    "TS_EXTRA_ARGS",
    "PROXMOX_URL",
    "PROXMOX_REALM",
    "PROXMOX_INSECURE_SKIP_VERIFY",
}
hidden = set()


def ct(cmd):
    r = subprocess.run(["pct", "exec", CT, "--", "sh", "-c", cmd], capture_output=True, text=True, timeout=60)
    if r.returncode:
        print(f"failed with {r.returncode}: {cmd[:60]}")  # the commands hold no secrets, their stderr might
        return ""
    return r.stdout.strip()


def js(cmd):
    out = ct(cmd)
    return json.loads(out) if out else None


def clean(v):
    """Cut a URL's query, and hide one that can hold a login, before the value is joined to others."""
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    head, sep, url = v.partition("://") if isinstance(v, str) else (v, "", "")
    return head + sep + ("hidden" if "@" in url else re.split("[?#]", url)[0]) if sep else v


def line(k, v):
    return f"{k}: {v if isinstance(v, str) else json.dumps(v)}"


def say(k, v):
    raw = line(k, v)
    known = "tskey-" in raw or any(h in raw or json.dumps(h)[1:-1] in raw for h in hidden)
    print(f"{k}: WITHHELD, held a secret" if known else line(k, clean(v)))


def note(name, value):
    value = str(value or "").strip("\"' ")
    if SECRET.search(name) and len(value) > 7 and not value.startswith("${"):
        hidden.add(value)
    return value


def mask(name, value):
    value = note(name, value)
    var = re.fullmatch(r"\$\{?(\w+)\}?|\$\{(\w+)\W.*\}", value)
    if var:
        return "from $" + (var[1] or var[2] + (" (required)" if ":?" in value else " (has a default)"))
    return "EMPTY" if not value else value if name.lstrip("-") in OPEN else "literal, hidden"


def args(cmd):
    out, cmd = [], shlex.split(cmd) if isinstance(cmd, str) else [str(c) for c in cmd or []]
    for i, c in enumerate(cmd):
        if re.fullmatch(r"--[\w-]+(=.*)?", c, re.DOTALL):
            f, eq, v = c.partition("=")
            v = v if eq else cmd[i + 1] if i + 1 < len(cmd) and not cmd[i + 1].startswith("--") else ""
            out.append(f"{f} = {mask(f, v)}")
    return out or f"{len(cmd)} words, no flags"


def program(test):
    words = [w for t in ([test] if isinstance(test, str) else test or []) for w in t.split()]
    words = words[1:] if words[:1] in (["CMD"], ["CMD-SHELL"], ["NONE"]) else words
    first = words[0] if words and re.fullmatch(r"[\w./-]+", words[0]) else "hidden"
    return f"{first}, {len(words)} words"


def addr(a):
    a = ipaddress.ip_address(a.strip("[]").split("%")[0].removeprefix("::ffff:"))
    if a.version == 4 and a in ipaddress.ip_network("100.64.0.0/10"):
        return "tailnet address"
    return str(a) if a.is_private else "public address"


def tailscale(where, run):
    s, p = js(run + "tailscale status --json") or {}, js(run + "tailscale debug prefs") or {}
    me = s.get("Self") or {}
    say(
        f"tailscale {where}",
        {
            "state": s.get("BackendState", "none"),
            "version": s.get("Version"),
            "hostname": me.get("HostName"),
            "online": me.get("Online"),
            "tags": me.get("Tags"),
            "key_expiry": me.get("KeyExpiry"),
            "accept_routes": p.get("RouteAll"),
            "accept_dns": p.get("CorpDNS"),
            "ssh": p.get("RunSSH"),
        },
    )


boxes = js("docker inspect $(docker ps -aq)") or []
for b in boxes:  # learn every secret before the first line is printed
    for e in b["Config"].get("Env") or []:
        note(*e.partition("=")[::2])
    args(b["Config"].get("Cmd"))
lab = next(
    (b["Config"]["Labels"] for b in boxes if "com.docker.compose.project" in (b["Config"].get("Labels") or {})), {}
)
home = lab.get("com.docker.compose.project.working_dir", "/opt/omni-provider")
files = lab.get("com.docker.compose.project.config_files", home + "/compose.yml")
env = [l.partition("=")[::2] for l in ct(f"cat {home}/.env 2>/dev/null || true").splitlines() if "=" in l and l.strip()[0] != "#"]
conf = re.findall(r"^( *)([\w.-]+): *(.*)$", ct(f"cat {home}/config.yaml 2>/dev/null || true"), re.MULTILINE)
for k, v in env + [c[1:] for c in conf]:
    note(k, v)
plan = js("docker compose -f " + files.replace(",", " -f ") + " config --no-interpolate --format json") or {}
for s in plan.get("services", {}).values():
    s["environment"] = s.get("environment") or {}
    if isinstance(s["environment"], list):
        s["environment"] = dict(e.partition("=")[::2] for e in s["environment"])
    s["environment"] = {k: mask(k, v) for k, v in s["environment"].items()}
    s["command"] = args(s.get("command"))
    if s.get("healthcheck"):
        s["healthcheck"]["test"] = program(s["healthcheck"].get("test"))
for l in open(f"/etc/pve/lxc/{CT}.conf"):
    if l[0] == "[":  # a snapshot's settings start here
        break
    if re.match(
        r"(arch|cores|dev\d|features|hostname|lxc\.(cgroup2\.\S+|mount\.entry)|memory|mp\d|nameserver|net\d|onboot|ostype|rootfs|swap|unprivileged):",
        l,
    ):
        l = re.sub(r"hwaddr=[^,]+", "hwaddr=hidden", l.strip())
        say("ct", " ".join(l.split()[:4]) if l.startswith("lxc.mount") else l)  # mount options can hold a password
    elif l.startswith("lxc."):
        say("ct", l.partition(":")[0].partition(" ")[0] + ": set")
say(
    "os",
    ct(
        ". /etc/os-release; echo $PRETTY_NAME; docker version -f '{{.Server.Version}}'; docker compose version --short; df -h / | tail -1"
    ),
)
say(
    "project",
    {"name": lab.get("com.docker.compose.project"), "files": files, "listing": ct(f"ls -lA {home}").splitlines()},
)
for n, s in plan.get("services", {}).items():
    keep = {
        "image",
        "container_name",
        "hostname",
        "command",
        "environment",
        "volumes",
        "devices",
        "cap_add",
        "privileged",
        "network_mode",
        "networks",
        "ports",
        "depends_on",
        "restart",
        "env_file",
        "healthcheck",
    }
    say(f"compose file, {n}", {k: v for k, v in s.items() if k in keep and v} | {"other keys": sorted(set(s) - keep)})
say(".env", {k.strip(): "set" if v.strip() else "EMPTY" for k, v in env})
for pad, k, v in conf:
    say(
        "config.yaml",
        f"{pad}{k} = " + (v if k in {"url", "tokenID", "insecureSkipVerify", "realm"} else "set" if v else "-"),
    )
omni = ct("getent ahostsv4 omni.spaceships.work").split()[:1]
say("omni name in ct", [addr(a) for a in omni])
for b in boxes:
    c, h, st = b["Config"], b["HostConfig"], b["State"]
    say(
        "container " + b["Name"],
        {
            "image": c["Image"],
            "id": b["Image"],
            "status": st["Status"],
            "health": (st.get("Health") or {}).get("Status"),
            "started": st["StartedAt"],
            "restarts": b["RestartCount"],
            "policy": h["RestartPolicy"]["Name"],
            "network": h["NetworkMode"],
            "mounts": [f"{m.get('Name') or m.get('Source')} -> {m['Destination']} rw={m['RW']}" for m in b["Mounts"]],
            "devices": [d["PathInContainer"] for d in h.get("Devices") or []],
            "cap_add": h.get("CapAdd"),
            "args": args(c.get("Cmd")),
            "env names": sorted(e.partition("=")[0] for e in c.get("Env") or []),
        },
    )
    if not st["Running"]:
        continue
    ns = f"nsenter -t {st['Pid']} -n "
    say(
        "  connected to",
        collections.Counter(
            f"{addr(p.rsplit(':', 1)[0])}:{p.rsplit(':', 1)[1]}"
            for p in (l.split()[3] for l in ct(ns + "ss -Htn state established").splitlines())
        ),
    )
    if omni:
        say("  route to omni via", re.findall(r"dev (\S+)", ct(ns + "ip route get " + omni[0])))
    log = re.findall(r'"level":"(\w+)"', ct(f"docker logs --tail 200 {b['Id']} 2>&1"))
    say("  last 200 log lines by level", collections.Counter(log))
    if "tailscale" in c["Image"]:
        tailscale("in " + b["Name"], f"docker exec {b['Id']} ")
tailscale("in ct itself", "")
for i in js("docker image inspect $(docker images -q --no-trunc | sort -u)") or []:
    say(
        "image",
        {
            "id": i["Id"],
            "tags": i["RepoTags"],
            "digests": i["RepoDigests"],
            "created": i["Created"],
            "used": i["Id"] in {b["Image"] for b in boxes},
            "labels": {
                k: v for k, v in (i["Config"].get("Labels") or {}).items() if k.startswith("org.opencontainers.image.")
            },
        },
    )
