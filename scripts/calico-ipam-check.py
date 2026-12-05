#!/usr/bin/env python3
"""Check that Calico runs in v1 mode and that every pod IP is in its IPAM.

WHY THIS EXISTS
---------------
On 2026-12-05, during the Kubernetes 1.37.3 upgrade, the Tigera operator
(v1.44.1) restarted while kube-apiserver was restarting. Its discovery saw
`projectcalico.org/v3` but not `crd.projectcalico.org/v1`, so it switched
Calico to "v3 CRD" mode: it created 22 `*.projectcalico.org` CRDs and set
`CALICO_API_GROUP=projectcalico.org/v3` on calico-node, Typha and
kube-controllers. The next operator instance came back in v1 mode, but the
calico-node pods that had rolled in between kept allocating pod IPs from the
empty v3 store. Two pods ended up with the same IP, and every node reported
Ready the whole time.

Nothing in Argo CD, tigerastatus or `kubectl get nodes` showed it. The only
reliable signal is comparing each pod's IP with the IPAM block that should
hold it, and checking the API group the Calico workloads were rendered with.

WHAT IT CHECKS
--------------
  * No Calico workload sets CALICO_API_GROUP (unset = crd.projectcalico.org/v1).
  * No `<plural>.projectcalico.org` CRDs exist. They shadow the aggregated
    calico-apiserver (kube-apiserver serves them as a Local APIService).
  * No two running pod-network pods share an IP.
  * Every running pod-network pod's IP is allocated, in the v1 IPAMBlocks, to
    that same namespace/pod.

A pod whose IP has no allocation is a failure, not a skip: that is exactly
what a pod addressed from the wrong store looks like.

USAGE
-----
    scripts/calico-ipam-check.py              # exit 1 on any finding
    scripts/calico-ipam-check.py --self-test  # no cluster needed

Fix for a mismatched pod: delete it, and its replacement is addressed from
the v1 store (runbooks/k8s-1.37-upgrade.md, "If the operator flips to v3").
"""

from __future__ import annotations

import argparse
import collections
import ipaddress
import json
import re
import subprocess
import sys

CALICO_WORKLOADS = (
    ("daemonset", "calico-node"),
    ("deployment", "calico-typha"),
    ("deployment", "calico-kube-controllers"),
)
V3_CRD_RE = re.compile(r"^[a-z]+\.projectcalico\.org$")
LIVE_PHASES = ("Running", "Pending")


def kubectl_json(*args: str) -> dict:
    result = subprocess.run(
        ["kubectl", *args, "-o", "json"], capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"kubectl {' '.join(args)} failed: {result.stderr.strip()[:300]}")
    return json.loads(result.stdout)


def api_group_findings(workloads: dict[str, dict]) -> list[str]:
    """Workloads rendered with a CALICO_API_GROUP (any value is v3 mode)."""
    findings = []
    for ref, obj in workloads.items():
        for container in obj["spec"]["template"]["spec"]["containers"]:
            for env in container.get("env") or []:
                if env.get("name") == "CALICO_API_GROUP":
                    findings.append(f"{ref}: CALICO_API_GROUP={env.get('value')!r}")
    return findings


def v3_crd_findings(crd_names: list[str]) -> list[str]:
    return [f"v3 CRD present: {name}" for name in crd_names if V3_CRD_RE.match(name)]


def allocations(blocks: list[dict]) -> dict[str, tuple[str | None, str | None]]:
    """IP -> (namespace, pod) for every allocated address in the v1 blocks."""
    owners = {}
    for block in blocks:
        spec = block["spec"]
        net = ipaddress.ip_network(spec["cidr"])
        attrs = spec.get("attributes") or []
        for offset, index in enumerate(spec.get("allocations") or []):
            if index is None:
                continue
            secondary = (attrs[index] if index < len(attrs) else {}).get("secondary") or {}
            owners[str(net[offset])] = (secondary.get("namespace"), secondary.get("pod"))
    return owners


def ipam_findings(pods: list[dict], blocks: list[dict]) -> list[str]:
    owners = allocations(blocks)
    live = [
        p
        for p in pods
        if not p["spec"].get("hostNetwork")
        and p["status"].get("phase") in LIVE_PHASES
        and p["status"].get("podIP")
    ]
    findings = []
    by_ip = collections.defaultdict(list)
    for pod in live:
        by_ip[pod["status"]["podIP"]].append(pod)
    for ip, holders in sorted(by_ip.items()):
        if len(holders) > 1:
            refs = ", ".join(f"{p['metadata']['namespace']}/{p['metadata']['name']}" for p in holders)
            findings.append(f"duplicate IP {ip}: {refs}")
    for pod in live:
        meta, ip = pod["metadata"], pod["status"]["podIP"]
        expected = (meta["namespace"], meta["name"])
        actual = owners.get(ip)
        if actual != expected:
            held = "unallocated" if actual is None else f"allocated to {actual[0]}/{actual[1]}"
            findings.append(
                f"{meta['namespace']}/{meta['name']} on {pod['spec'].get('nodeName')}: {ip} {held}"
            )
    return findings


def run_cluster() -> int:
    workloads = {
        f"calico-system/{kind}/{name}": kubectl_json("get", kind, name, "-n", "calico-system")
        for kind, name in CALICO_WORKLOADS
    }
    crds = [c["metadata"]["name"] for c in kubectl_json("get", "crd")["items"]]
    pods = kubectl_json("get", "pods", "--all-namespaces")["items"]
    blocks = kubectl_json("get", "ipamblocks.crd.projectcalico.org")["items"]
    if not blocks:
        raise RuntimeError("no v1 IPAMBlocks found; refusing to report a clean result")

    findings = api_group_findings(workloads) + v3_crd_findings(crds) + ipam_findings(pods, blocks)
    print(f"pods checked: {len(pods)}  ipam blocks: {len(blocks)}  findings: {len(findings)}")
    for finding in findings:
        print(f"  {finding}")
    return 1 if findings else 0


def _pod(ns: str, name: str, ip: str, host: bool = False) -> dict:
    return {
        "metadata": {"namespace": ns, "name": name},
        "spec": {"nodeName": "node01", "hostNetwork": host},
        "status": {"phase": "Running", "podIP": ip},
    }


def self_test() -> int:
    block = {
        "spec": {
            "cidr": "192.168.1.0/30",
            "allocations": [0, None, 1, None],
            "attributes": [
                {"secondary": {"namespace": "a", "pod": "one"}},
                {"secondary": {"namespace": "b", "pod": "two"}},
            ],
        }
    }
    clean = [_pod("a", "one", "192.168.1.0"), _pod("b", "two", "192.168.1.2"),
             _pod("kube-system", "host", "10.0.10.1", host=True)]
    assert ipam_findings(clean, [block]) == [], "clean fixture must pass"

    split = clean + [_pod("c", "three", "192.168.1.2"), _pod("d", "four", "192.168.1.1")]
    found = ipam_findings(split, [block])
    assert any("duplicate IP 192.168.1.2" in f for f in found), found
    assert any("c/three" in f and "allocated to b/two" in f for f in found), found
    assert any("d/four" in f and "unallocated" in f for f in found), found

    ds = {"spec": {"template": {"spec": {"containers": [
        {"env": [{"name": "CALICO_API_GROUP", "value": "projectcalico.org/v3"}]}]}}}}
    assert api_group_findings({"ds": ds}), "v3 API group must be reported"
    assert v3_crd_findings(["tiers.projectcalico.org", "tiers.crd.projectcalico.org"]) == [
        "v3 CRD present: tiers.projectcalico.org"
    ]
    print("self-test OK")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--self-test", action="store_true", help="run fixtures, no cluster")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    try:
        return run_cluster()
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
