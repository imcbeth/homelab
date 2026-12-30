# Homelab Repository Reference Guide

**Repository:** imcbeth/homelab
**Cluster:** 5x Raspberry Pi 5 (16GB each) Kubernetes Homelab

---

## Critical Files

| File | Purpose | When to Use |
|------|---------|-------------|
| `TODO.md` | Active roadmap and priorities | Planning next tasks |
| `.claude/notes/CURRENT.md` | Recent sessions + current state | Understanding context |
| `.claude/notes/REFERENCE.md` | Stable patterns and gotchas | This file |
| `.claude/notes/sessions/` | Archived session history | Historical lookups |
| `k8s-docs-n37/docs/applications/*.md` | Application documentation | Deep-dive into specific apps |
| `manifests/applications/*.yaml` | ArgoCD Applications | Understanding deployment structure |
| `manifests/base/<app>/values.yaml` | Helm chart values | Modifying application configuration |

---

## Common Patterns

### PR-Required Workflow
- Direct pushes to `main` branch are blocked
- All changes require:
  1. Create feature branch
  2. Make changes
  3. Create PR
  4. Merge PR
  5. ArgoCD auto-deploys within ~3 minutes

### Secrets Management (Sealed Secrets)
- Most secrets managed via SealedSecrets (GitOps-compatible)
- Encrypted SealedSecret YAML files stored in Git
- Sealed Secrets controller decrypts at runtime
- Use `kubeseal` CLI to encrypt new secrets:
  ```bash
  kubeseal --cert <(kubectl get secret -n kube-system -l sealedsecrets.bitnami.com/sealed-secrets-key=active -o jsonpath='{.items[0].data.tls\.crt}' | base64 -d) --format yaml < secret.yaml > sealed-secret.yaml
  ```
- Bootstrap secrets (ArgoCD SSH key) still require manual apply
- Sealing key backed up to Synology NAS

### Multi-source ArgoCD Applications
- Chart source: Upstream Helm chart (versioned)
- Path source: Local values + custom resources
- Values file referenced via `$values/manifests/base/<app>/values.yaml`

### Kustomization Pattern (kube-prometheus-stack)
- When path source has `kustomization.yaml`, ArgoCD uses Kustomize
- Explicitly list resources to avoid parsing non-K8s files (e.g., values.yaml)
- Exclude git-crypt encrypted files

### Sync Wave Order
```
-100: tigera-operator (CNI foundation)
 -50: argocd (self-management)
 -45: istio-base (mesh CRDs)
 -44: istiod (mesh control plane)
 -42: istio-cni, istio-ztunnel (mesh data plane)
 -40: network-policies (must be in place before workloads)
 -35: metallb (provides LoadBalancer IPs)
 -30: ingress-nginx (ingress controller)
 -25: sealed-secrets (decrypt secrets)
 -10: cert-manager (provides certificates)
  -9: external-dns (manages DNS records)
  -8: argo-workflows (CI/CD automation)
  -7: localstack (S3 mock for Velero)
  -6: gatekeeper (admission control + ConstraintTemplates)
  -5: gatekeeper-policies, synology-csi, velero, falco
   0: (default) most applications
```

---

## Known Gotchas and Solutions

| Gotcha | Solution | Reference |
|--------|----------|-----------|
| Filename matching git-crypt `*secret*` pattern | Avoid "secret" in non-secret resource filenames | 2026-01-13 |
| fsGroup in container securityContext | Use `podSecurityContext` for fsGroup, not `securityContext` | 2026-01-13 |
| SealedSecret encryption corruption | Use `kubeseal ... > file.yaml`, not copy-paste | 2026-01-14 |
| Helm-managed secrets conflict with SealedSecret | Don't use SealedSecret for Helm chart secrets | 2026-01-14 |
| Empty kustomization.yaml fails ArgoCD | Add `resources: []` for valid empty kustomization | 2026-01-13 |
| Synology CSI v1.2.1 node plugin iscsiadm regression | Use v1.2.0 for node plugin, keep sidecars upgraded | 2026-01-07 |
| Trivy ServiceMonitor not discovered by Prometheus | Use `serviceMonitor.labels` (not `additionalLabels`) with `release: kube-prometheus-stack` | 2026-01-05 |
| snapshot-controller/csi-snapshotter v8.x RBAC | Add `patch` verb for volumesnapshotcontents and groupsnapshot API group | 2026-01-11 |
| VolumeSnapshot stuck with finalizers | Use `kubectl patch` to remove finalizers | 2026-01-05 |
| Loki singleBinary + external caches | Use internal caching, disable chunksCache/resultsCache | 2026-01-05 |
| NetworkPolicy K8s API egress with Calico | Allow BOTH ClusterIP (10.96.0.1/32:443) AND control plane network (10.0.10.0/24:6443) | 2026-01-24 |
| Istio Ambient transparent proxy NetworkPolicy | HBONE port 15008 must be allowed from source namespace (not just istio-system) - source IP preserved | 2026-01-28 |
| Istio ArgoCD perpetual OutOfSync | Helm chart adds operator labels at runtime; use jqPathExpressions ignoreDifferences - cosmetic only, apps work fine | 2026-01-28 |
| Gatekeeper ConstraintTemplate/Constraint CRD ordering | Split into 2 ArgoCD Apps - templates create CRDs that constraints depend on; ArgoCD validates ALL resources before syncing | 2026-02-06 |
| ArgoCD multi-source ref+path duplicate rendering | Source with both `ref:` and `path:` renders manifests AND serves as values ref; remove `path:` from ref-only sources | 2026-02-06 |
| ServerSideApply DaemonSet drift | Must ignore ALL K8s-defaulted fields (imagePullPolicy, readinessProbe defaults, dnsPolicy, etc.) not just labels/annotations | 2026-02-05 |
| Tigera operator Installation CR drift | Operator populates finalizers and ipPool defaults at runtime; add to ignoreDifferences | 2026-02-05 |
| Application manifests not auto-deployed | `manifests/applications/*.yaml` require `kubectl apply` to update in-cluster; ArgoCD self-management doesn't manage them | 2026-02-05 |
| trivy-server values path wrong | Chart uses `trivy.server.resources`, NOT `trivyServer.resources`; `trivyServer` is silently ignored | 2026-02-11 |
| StatefulSet VolumeClaimTemplate immutable | Cannot change storageClassName on existing StatefulSet; omit to match existing PVC or delete/recreate | 2026-02-11 |
| Force=true incompatible with ServerSideApply | `--force` and `ServerSideApply=true` are mutually exclusive in ArgoCD (hard error). Use normal sync. `Replace=true` IS compatible with SSA. | 2026-02-13 |
| Stale sync annotations break auto-sync | Manual `kubectl annotate` with `argocd.argoproj.io/sync: force` persists and breaks all subsequent auto-syncs. Clean up with `kubectl annotate app <name> -n argocd argocd.argoproj.io/sync- argocd.argoproj.io/sync-options-` | 2026-02-13 |
| ingress-nginx webhook job Helm keys | Chart has TWO job types: `createSecretJob.resources` and `patchWebhookJob.resources`. The `patch.resources` key controls image/pod config, NOT the container | 2026-02-14 |
| DNS egress NetworkPolicy AND vs OR | `namespaceSelector` + `podSelector` in SAME list item = AND (correct). As SEPARATE list items = OR (allows all kube-system pods, not just kube-dns) | 2026-02-14 |
| Gatekeeper denies hook jobs too | Removing a namespace from exclusion means ALL pods including Helm hook jobs need limits. Audit `redisSecretInit`, `createSecretJob`, `patchWebhookJob` etc. | 2026-02-14 |
| ArgoCD redisSecretInit resources | Top-level `redisSecretInit.resources` key (not under `redis.`). Missing limits block ArgoCD sync entirely when namespace not excluded from Gatekeeper | 2026-02-14 |
| Tigera Installation CR resource overrides | `typhaDeployment`, `csiNodeDriverDaemonSet`, `calicoKubeControllersDeployment` in Installation spec. `apiServerDeployment` in APIServer spec. | 2026-02-14 |
| Calico IPIP breaks ipBlock NetworkPolicy rules | IPIP encapsulation rewrites source IP for cross-node traffic. `ipBlock` matching node IPs only works same-node. Use bare port rules (no `from`) for API server → webhook traffic | 2026-02-15 |
| calico-apiserver CPU throttling | 100m CPU causes intermittent handler timeouts on `/apis/projectcalico.org/v3` during burst API discovery. Bumped to 250m | 2026-02-15 |
| PrometheusRule `or` with label override | Using `or` across different metric `severity` values + alert `labels.severity` override causes duplicate labelsets. Use `max by()` aggregation instead of `or` | 2026-02-15 |
| HookSucceeded race condition | `HookSucceeded` delete policy on fast jobs causes ArgoCD informer to miss completion. Use `BeforeHookCreation` — keeps job until next sync | 2026-02-15 |
| ArgoCD stuck operation — two fields | Clear BOTH `/status/operationState` AND `/operation` (pending ops). Auto-sync creates `/operation` which races with manual sync | 2026-02-15 |
| Auto-sync exponential backoff | After repeated failures, auto-sync enters backoff. Clear `/operation` and trigger manual sync, or wait | 2026-02-15 |
| MetalLB speaker has 7 containers | Main `speaker.resources` + `frr`, `reloader`, `frrMetrics`, and 3 init containers (`cpFrrFiles`, `cpReloader`, `cpMetrics`). All need limits for Gatekeeper | 2026-02-15 |
| cert-manager Application not applied | Limits existed in git Application spec but were never `kubectl apply`'d. Always apply Application manifests post-merge | 2026-02-15 |
| Promtail labeldrop after labelmap | labeldrop doesn't work after labelmap; use selective labelmap regex instead to capture only needed labels | 2026-01-28 |
| Loki 15 label limit with Istio | Istio pods have 17+ labels; use selective labelmap in promtail to stay under limit | 2026-01-28 |
| Hairpin NAT for internal probes | Pods can't reach external IPs routing back to cluster; use hostAliases to map to ClusterIP | 2026-01-29 |
| external-dns subdomain zone filtering | Use parent zone as domain-filter (n37.ca not k8s.n37.ca) - ingresses specify exact hostnames | 2026-01-25 |
| external-dns-unifi + unipoller restarting together = the UniFi gateway is unresponsive to polling | **Operator knowledge, 2026-10-16.** When both pods restart in the same window, the UDR has stopped answering API/polling requests — typically under high load. **Internet traffic keeps flowing**, so the network looks fine from a user's seat; what breaks is metrics collection and DNS record reconciliation. Treat paired restarts as a gateway-health signal, not two separate app faults. The restarts are the correct response: external-dns treats a webhook timeout as fatal and exits, and Kubernetes retries with backoff until the gateway answers. Check whether restarts are CLUSTERED in one day (`scripts/cluster-restarts.py --since 7d`) — chronic daily restarts would mean something else. 2026-10-13 produced 55 in one day and zero on the surrounding days. | 2026-10-16 |
| Synology CSI v1.4.0 image declares USER 1000 — a bare tag bump breaks mounts | v1.3.1 and earlier run as root (image config `User` is null). **v1.4.0 sets `USER 1000`**, and `privileged: true` does NOT change the runtime user — upstream had to add `runAsUser: 0` to `node.yml` for exactly this. Our vendored `node.yml` carries only `privileged: true`, so bumping the tag alone would run the node plugin as uid 1000 and fail every mount/format. **Any move to v1.4.0+ must add `runAsUser: 0` to the `csi-plugin` container in the same commit.** This is the concrete reason `synology/synology-csi` stays in Renovate `ignoreDeps`: a Renovate PR is a bare tag bump. | 2026-10-08 |
| Synology CSI v1.4.0 is not on Docker Hub | The GitHub release exists (2026-09-15) but the image was never published — `synology/synology-csi` tags end at `v1.3.1`. Release notes are not proof of an installable image; check the registry tag list before planning an upgrade. | 2026-10-08 |
| pvc-writability-prober falls back to the node plugin for distroless pods | The in-workload probe execs `sh -c`, which cannot start in grafana/loki/zot (distroless, no shell). It used to log `probed 8 PVC(s); 0 not writable, 3 unprobeable` — which READ like full coverage while 3 of 8 volumes went untested. **Fixed 2026-10-08 (PR #1023):** on `unprobeable` it retries through the `synology-csi-node` pod on the same node at `/var/lib/kubelet/pods/<uid>/volumes/kubernetes.io~csi/<pv>/mount`. Now reports `0 unprobeable, 3 via node-plugin fallback`, and `pvc_writable` carries a `method="workload\|node-plugin"` label. The fallback requires the path to be a real mountpoint (device-number comparison against the parent) — without that gate a detached volume would send root writes to the node's root disk. | 2026-10-08 |
| Synology CSI fsGroup race with SQLite | Add `fsGroupChangePolicy: OnRootMismatch` to podSecurityContext | 2026-01-25 |
| Loki distributed mode conflict | Set `replicas: 0` for caches explicitly | 2026-01-05 |
| Velero CSI + Kopia conflict | Use CSI exclusively, set `defaultVolumesToFsBackup: false` | 2026-01-05 |
| CSI snapshots not working | Deploy snapshot-controller alongside CSI driver | 2026-01-05 |
| values.yaml parsed as K8s manifest | Create kustomization.yaml with explicit resource list | 2025-12-27 |
| Git-crypt encrypted secrets fail in ArgoCD | Exclude from kustomization, apply manually | 2025-12-27 |
| Base64 control characters | Use `echo -n` when encoding | 2025-12-27 |
| PrometheusRule not picked up | Add `release: kube-prometheus-stack` label | 2025-12-27 |
| AlertManager smtp_auth_username_file | Use `smtp_auth_username` (plain string) instead | 2025-12-27 |
| Node-exporter unreachable | Use `hostNetwork: false`, `hostPID: true` | 2025-12-26 |
| Kustomize patch namespace must match upstream | Patches target resources by ID (name+namespace). Must use upstream namespace (e.g. `kube-system`), not kustomization `namespace:` override. Namespace transformer runs AFTER patch resolution | 2026-02-27 |
| Gatekeeper max memory limit is 2Gi | `container-limits` constraint caps memory at 2Gi. Always check before setting limits above this threshold | 2026-02-27 |
| Redis-stack module memory overhead | `maxmemory` only caps key data, not module overhead (RediSearch, TimeSeries, etc.). Container limit must account for both. Use TTL + maxmemory-policy to control growth | 2026-02-27 |
| bitnami/kubectl image has no python3 | Image includes kubectl, jq, curl, bash, awk — NOT python3 or wget. Use jq for JSON construction in CronJob scripts | 2026-03-01 |
| Loki and Alloy containers have no shell and no wget/curl | Both are distroless. `kubectl exec <pod> -- wget -qO- localhost:PORT/metrics` fails with `executable file not found`, and with `2>/dev/null` it returns an EMPTY STRING rather than an error — which reads exactly like "the metric does not exist". This produced two false conclusions on 2026-10-08: that a drop-stage counter had never fired (it was at 256) and that the Loki ruler had no rules (it had 9 in 4 groups). Query Prometheus instead, or `kubectl port-forward` and curl from the host. **Never let an empty response stand in for a negative result.** | 2026-10-08 |
| CronJob specs not updating via apply | `kubectl apply` may not update CronJob spec. Delete then apply to force update | 2026-03-01 |
| ModSecurity WAF impractical on Pi | OWASP CRS requires ~512-768Mi memory, exceeds 256Mi ingress-nginx limit. Not justified for private 10.0.10.0/24 network | 2026-03-01 |
| ArgoCD prune+SSA recreates PVCs on chart upgrade | `prune: true` + SSA deletes and reprovisions PVCs → new iSCSI LUN, old LUN orphaned on NAS. Fix for standalone PVCs: `argocd.argoproj.io/sync-options: Prune=false` annotation (via `persistence.annotations` in values). Fix for StatefulSet VCTs: `ignoreDifferences: .spec.volumeClaimTemplates`. See `docs/troubleshooting/argocd-pvc-protection.md` | 2026-04-17 |
| Released PVs = orphaned iSCSI LUNs | Retain policy keeps LUN on NAS indefinitely. Each Released PV wastes NAS storage. Audit `kubectl get pv \| grep Released` regularly. Delete PV object AND manually delete LUN in DSM iSCSI Manager. | 2026-04-17 |
| iSCSI "Portal doesn't exist" NAS warning | Released PV whose NAS target is broken/deleted + stale `/etc/iscsi/nodes/` entry on node. Fix: delete NAS LUN from DSM, `kubectl delete pv`, remove stale entry via `kubectl exec -n synology-csi <node-pod> -c csi-plugin -- rm -rf /host/etc/iscsi/nodes/<iqn>`. See `docs/troubleshooting/iscsi-synology.md` | 2026-04-17 |
| iSCSI REOPEN loop | NAS session stale after network blip. Fix: DSM disable+re-enable target, then `kubectl delete volumeattachment <name>` to force clean detach/re-attach cycle. Data is never at risk. | 2026-04-17 |
| Kustomize remote resource + resource limits patch | `resources: [https://raw.githubusercontent.com/...]` in kustomization.yaml fetches upstream at sync time. Use strategic merge patch to add fields (e.g. resource limits) to upstream Deployments without forking. Consolidates multi-source ArgoCD Application to single Kustomize source. | 2026-04-17 |
| apiextensions/v1 CRD field defaulting | Server-side defaults `additionalPrinterColumns[].priority=0` and `spec.conversion.strategy=None`. Any CRD-shipping chart that goes OutOfSync indefinitely is probably hitting one of these. Add both to `ignoreDifferences` | 2026-06-04 |
| Orphan VolumeSnapshotContents hammer DSM | `synology-csi-snapshotter` retries every error VSC every reconcile. 283 orphans from old DR tests pegged NAS CPU at 100%. `vsc-orphan-janitor` CronJob prevents recurrence (PR #724) | 2026-06-04 |
| ArgoCD selfHeal does NOT restore `.spec.replicas` drift | Manual `kubectl scale` mutates the spec. `argocd-application-controller` doesn't hold SSA ownership of `.spec.replicas`, so the drift is invisible to selfHeal. After cluster shutdown, MANUALLY re-scale workloads back up — symmetric to shutdown sequence | 2026-06-04 |
| Pod-to-MetalLB VIP hairpin | `KUBE-EXT` chain only DNATs LoadBalancer VIPs for `src-type LOCAL`. Pod traffic silently drops. Non-meshed pods MUST use ClusterIP DNS. Meshed pods work via ztunnel HBONE bypass | 2026-06-02 |
| HBONE bypass requires BOTH ends ambient-meshed | Traffic from meshed pod to non-meshed pod is direct TCP (no HBONE), so bare port 15008 ingress rule on destination is irrelevant. Destination must allow source pod IP on the actual application port | 2026-06-02 |
| The Istio Gateway API gateway reaches EVERY ambient backend over HBONE -- the backend namespace must admit istio-system on 15008 | Check the gateway's Envoy cluster endpoints (`pilot-agent request GET clusters | grep <svc>`): `envoy://connect_originate/<pod>:<port>` = HBONE. `connection_security_policy=unknown` in istio_requests_total does NOT mean plain TCP. **2026-11-15:** the grafana cutover (#1193) returned 503 UC for every request until istio-system was added to default's 15008 allowlist (#1194); localstack had worked only because #1191 added the same entry, and #1193 removed it on a wrong "plain TCP" reading (fixed #1195). Combined with a usage-limit pause this left grafana unreachable on the LAN ~18:59-21:53Z (EndpointDown critical fired). Non-meshed backends instead need an app-port rule from istio-system. Cut over as route+policy WITH the Ingress kept (external-dns publishes both IPs, both work), verify via --resolve, THEN delete the Ingress | 2026-11-15 |
| Finding a namespace's callers for an AuthorizationPolicy: use `count_over_time(istio_tcp_connections_opened_total{reporter="destination",destination_workload_namespace="X"}[30d])`, NOT `increase(...[30d]) > 0` | A short-lived pod (Job, CronJob, workflow step) is scraped once or twice, and `increase()` needs two samples, so its series vanish from the result. **2026-11-15:** the O8 policy for `default` was built from `increase()` and missed `argo-workflows/sa/cluster-healthcheck` -> Alertmanager 9093 (the daily healthcheck's evaluate step); a re-audit of all five namespaces with `count_over_time` found it before the next run (#1220). The metric has no port label -- take ports from the destination's container ports, or from ztunnel access logs (`dst.hbone_addr=<ip>:<port>`). For a negative test, check ztunnel's log says `policy rejection`: a wget can fail for other reasons (it did -- wrong Service name) | 2026-11-15 |
| Between two ambient-meshed pods, NetworkPolicy APPLICATION-port rules are not enforced at all | HBONE arrives on 15008 and ztunnel delivers the connection inside the destination pod, so the only rule evaluated is the one admitting 15008 -- and on 2026-11-15 all 11 ambient namespaces admitted 15008 from anywhere, with 0 AuthorizationPolicies. Proven: meshed `default/prometheus` reached `argo-events` NATS 4222 and 8222 (both restricted to argo-events itself); a non-meshed control (cert-manager 9403, not admitted) timed out. A rule like "4222 from podSelector: {}" in an ambient namespace documents intent but enforces nothing. Port-level control there needs Istio AuthorizationPolicy; tracked as O8 in TODO.md | 2026-11-15 |
| In ambient mode a bare TCP connect ALWAYS succeeds -- never use it to test reachability | The caller's own ztunnel accepts `connect()` locally and only then opens HBONE to the destination, so `/dev/tcp`, `nc -z` or a socket open reports CONNECTED even when NetworkPolicy drops the HBONE SYN. 2026-11-15: the O8 pilot looked like it had failed (kafka -> unipoller "CONNECTED") while ztunnel on both nodes logged `connection timed out, maybe a NetworkPolicy is blocking HBONE port 15008`. Test with something that needs the SERVER to answer (an HTTP GET, a protocol banner) or read the ztunnel log on the destination's node. Also: a newly blocked flow starts a new `istio_tcp_connections_failed_total` series, and `increase()` reads its first value as 0 | 2026-11-15 |
| NetworkPolicy fixes need both directions — INCLUDING same-namespace | When policy declares Egress, same-ns pod-to-pod is DENIED without explicit intra-ns rule. Hit 5 times during PVC RO automation series (#736, #738, #739, #746, #747, #763). Cross-component path checklist: src egress + dst ingress + intra-ns rule (if same-ns) + HBONE (if mesh) | 2026-06-21 |
| `/host/proc/mounts` is per-container, not host | Symlinks to `/proc/self/mounts` resolving to reader's mount ns. Use `/host/proc/1/mounts` to get HOST init's mount table regardless of PID namespace | 2026-06-05 |
| ArgoCD "Synced + Healthy" ≠ "applied + working" | (1) SSA field-ownership disagreements can leave cluster in pre-change state silently (PR #739 broken NetPol never propagated). (2) For CronJobs, ArgoCD checks resource exists, not whether the Jobs actually succeed (16-day silent outage). Always verify NetworkPolicy with `kubectl get` after sync; alert on Job success independently | 2026-06-07 |
| Don't build auto-remediation depending on system being remediated | The PVC RO remediator queried Prometheus → silent no-op for 16 days when Prom's PVC went RO. Solution: query source of truth as directly as possible. Monitor pods' `/metrics` has no upstream dependencies (PR #753) | 2026-06-21 |
| `set -e` + `grep` no-match is a trap | `grep` exits 1 on no match. Cluster-healthy state IS no-match. With `set -e`, healthy case looks identical to script failure. Always `\|\| true` the no-match path. Caused remediator to silently fail every healthy run (PR #764) | 2026-06-21 |
| iSCSI globalmount RO independent of pod-mount RO | A pod's CSI mount is a bind-mount of the CSI driver's globalmount. If globalmount itself is RO, pod-delete creates fresh pod that bind-mounts the same RO globalmount. Fix: cross-node reschedule (cordon + delete pod → schedules elsewhere → CSI does fresh attach) | 2026-06-21 |
| CronJob `failedJobsHistoryLimit` affects forensics | Default 3 means at 2-min cadence you have 6 min of failure history. Useful for normal debugging, useless for a 16-day silent incident. Bump to ~50 for incident retention | 2026-06-21 |
| ~~Renovate chart minor bumps may need manual sync~~ | **CORRECTED 2026-07-12:** chart-label drift after chart bumps DOES selfHeal within ~30-60s. The prior belief that manual sync was required was misdiagnosis — we were force-syncing before selfHeal had a chance. Reproduced with a controlled SSA-label drift test: `selfHeal: true` (which every app has) recovered `helm.sh/chart` corruption in 30s. When in doubt, wait 60s before intervening | 2026-06-21 → 2026-07-12 |
| Chart switching RollingUpdate → Recreate | Argo-events 2.4.22 chart switched strategy. Existing Deployment retains K8s-defaulted `rollingUpdate` fields that SSA can't remove (not owned by argocd-controller). Fix: `kubectl delete deployment <name>` — ArgoCD recreates clean | 2026-06-21 |
| Bitnami chart repo URL discontinued | `bitnami-labs.github.io/sealed-secrets` returning 404 (chart repo URL may have moved). Runtime controller still healthy but ArgoCD can't reconcile. Check `bitnamicharts.com` redirects or pin chart locally | 2026-06-21 |
| Helm charts silently drop unknown values keys | Charts render only the keys they know; extra keys emit no error. `redis.config` (a map) was ignored by falcosidekick chart for months (876 Redis OOMKills) — correct key was `webui.redis.customConfig` (a list of strings). When a config change appears to have no effect, verify with `helm template <chart> -f values.yaml` and grep for the expected rendered output before assuming the runtime is broken | 2026-07-13 |
| CRD schema drift the apiserver strips can never converge | Chart-rendered `properties: {}` inside a CRD openAPIV3Schema is REMOVED by the apiserver on persist, so desired != live forever and selfHeal retries indefinitely. Distinct from chart-label drift (selfHeal clears that in 30-60s). Symptom: app permanently OutOfSync on a one-line diff prefixed `>`. Fix: `ignoreDifferences` scoped to the specific CRD + jqPathExpression for that node — never the whole schema, or real changes get masked. Hit strimzi 1.2.0 on `kafkas.kafka.strimzi.io` (PR #887). Same family as the apiextensions/v1 defaulting gotcha | 2026-09-07 |
| Verify a version-support matrix from the FULL manifest, not a snippet | Nearly rejected strimzi 1.2.0 believing it dropped Kafka 4.2.1 — that read came from a truncated `STRIMZI_KAFKA_IMAGES` env dump showing only its first line (`4.2.0=...`). Grepping the whole rendered manifest showed 1.2.0 supports 4.2.0/4.2.1/4.3.0/4.3.1 — it ADDS a version and drops nothing. For any "does the new version still support X" question, extract the complete list (`helm template ... \| grep -oE '<pattern>' \| sort -u`) before concluding | 2026-09-07 |
| A watcher must not share a failure mode with what it watches | Obvious stated plainly, easy to violate in practice. Building a dead-man switch for the pvc-ro-remediator (which guards against iSCSI PVCs going read-only) disqualified every in-cluster candidate — Prometheus, Uptime Kuma, Grafana and Loki ALL sit on iSCSI PVCs, so each would have shared the exact failure being watched. The answer was a CronJob with no volumes at all: K8s API + DNS + SMTP only, emailing via curl's `smtps` (PR #904). When adding monitoring, enumerate the watcher's dependencies and check none overlaps the watched failure mode | 2026-09-07 |
| CFS throttling cannot be fixed by raising CPU limits | Throttling is accounted per 100ms period, so a burst-then-idle process wanting a full core for a few ms is throttled no matter how large the quota. Measured 2026-09-07: tripling node-exporter's limit dropped utilization 15%→4.7% and scrape time 801ms→205ms, but throttling only fell 51%→29%. Clearing a 25% threshold would need ~1000m on a process averaging 14m. Raise limits for real latency wins; do NOT expect the throttle percentage to follow. Alert on throttling AND utilization together | 2026-09-07 |
| Alert thresholds must match the cadence of what they watch | A flat 24h staleness threshold applied to a WEEKLY backup schedule (`0 3 * * 0`) fires ~6 days out of 7 while the backup succeeds on time. Split rules per cadence and match schedule names POSITIVELY (`schedule=~"velero-daily-.*"`) rather than negating — a newly added schedule then shows up as an un-alerted gap instead of silently inheriting the wrong threshold. Caught 2026-09-07 on the very alert resurrected from 198 days dormant (PR #889) | 2026-09-07 |
| `> 0` is the wrong threshold for security-finding alerts | `CriticalVulnerabilitiesDetected` used `sum by (image,namespace,resource)(...) > 0`, producing 51 permanently-firing alerts — one per workload with any critical CVE. Upstream base images always carry some criticals; that is steady state, not an incident, and the alert never resolves. Trivy exposes no `fixed_version` label so actionable-only filtering is impossible. Alert on CHANGE (`24h delta > 0`) and OUTLIERS (`per-image > 10`) instead. 51 permanent → 5 actionable + 1 regression signal (PR #890) | 2026-09-07 |
| Fixing a dormant alert is only half the job | After resurrecting a rule that never loaded, immediately check its threshold is correct for what it watches. The Velero delayed alert went from 198 days silent (2026-07-31) to firing 6 days a week (2026-09-07) — silence traded for noise, ignored either way. Verify a newly-loaded rule both LOADS and produces a sane firing rate | 2026-09-07 |
| trivy-operator reports outlive the workload | One VulnerabilityReport is written per ReplicaSet, and Kubernetes retains old ReplicaSets (`revisionHistoryLimit`, default 10). After three argocd upgrades in one day, reports existed for v3.4.5, v3.5.0 and v3.5.2 while only v3.5.2 was running — inflating CVE counts with undeployed images. Confirm an image is live before chasing it: `kubectl get pods -A -o jsonpath='{range .items[*]}{.spec.containers[*].image}{"\n"}{end}' \| sort -u \| grep <image>` | 2026-09-07 |
| Renovate prConcurrentLimit refills the queue as you drain it | `renovate.json` has `prConcurrentLimit: 10` + schedule `after 6am and before 9pm on saturday and sunday`. Inside that window Renovate tops the open-PR count back up to 10 every time you merge a batch — 2026-09-06 saw three waves (#850-859 → #864-874 → #876-882) in ~3 hours. It is a metered queue, not an infinite backlog. **Apply Renovate batches AFTER the weekend window closes (Mon-Fri)**, when the queue is static and you can see the true scope in one pass | 2026-09-06 |
| ArgoCD stale-repo-cache is the NORM for chart bumps, not an anomaly | Observed 14x+: gatekeeper + cert-manager (2026-07-14), kps 89.2.4 + argo-cd 10.8.1 (2026-09-06), then ALL TEN apps in the 2026-09-06 second wave simultaneously — including plain `base/` git-source files (cloudflared, pvc-ro-remediator), not just Helm chart sources. Every time, ArgoCD reported `Synced + Healthy` while the pod still ran the OLD image. Treat "verify the running pod image after a chart bump" as a mandatory step, not a spot check: `kubectl get deploy/sts <name> -o jsonpath='{.spec.template.spec.containers[0].image}'`. Fix is always `argocd.argoproj.io/refresh=hard` + explicit sync-patch | 2026-09-06 |
| ArgoCD stale-repo-cache after chart bump | After merging a chart bump and `kubectl apply`ing the Application manifest, ArgoCD may render from a cached older chart version and report `Synced + Healthy` against that render — runtime pod stays on the OLD image. Distinct from the chart-label drift pattern (which is Synced+labels-mismatched). Fix: `kubectl annotate application <name> -n argocd argocd.argoproj.io/refresh=hard --overwrite` + explicit sync-patch. Verify by checking the actual pod image, not just ArgoCD status. Caught with gatekeeper 3.22.2→3.23.0 on 2026-07-14 | 2026-07-14 |
| Redis maxmemory doesn't cap module or fork overhead | For redis-stack with modules on a tight container limit, `maxmemory` bounds only key data. RediSearch/TimeSeries modules add ~300 MiB. BGSAVE fork COW can spike RSS to ~1.5x. Budget for a 2Gi container: `maxmemory + 300MB + (0.5 * maxmemory)` should fit. Disable RDB with `save ""` if persistence isn't essential — removes the fork spike source. Falco Redis needed 1000mb maxmemory + `save ""` to stop OOMing in a 2Gi container | 2026-07-14 |
| Redis `save ""` disables NEW snapshots but leaves OLD dump.rdb on disk | Redis loads `dump.rdb` on every startup regardless of the `save` config. If you disable persistence but the file exists (from before), pods reload 1+ GiB of stale data every restart → memory spike → OOMKill loop. Recovery: `kubectl exec ... rm /data/*.rdb` + `redis-cli FLUSHDB` + delete pod. Fresh pod boots empty | 2026-07-14 |
| Redis memory profile diagnosis pattern | For any Redis OOM investigation on this cluster: `redis-cli INFO memory` (used vs peak vs RSS), `redis-cli DBSIZE` (key count), `redis-cli MODULE LIST` (redis-stack overhead source), `redis-cli --scan \| head` (key patterns), `redis-cli TTL <key>` (retention), `kubectl exec ... ls -lh /data` (persisted files). Solved the 3-PR Falco Redis OOM saga in one profile pass — the 322 MB stale dump.rdb was invisible without checking /data | 2026-07-14 |
| Backblaze B2 rejects velero-plugin-for-aws ≥ v1.14 | v1.14.x sends `x-amz-tagging` on every PutObject; B2 returns HTTP 400 InvalidArgument, failing EVERY backup. Pin `velero/velero-plugin-for-aws` to **v1.13.2** (predates object tagging). MUST be in renovate.json `ignoreDeps` — a comment pin alone doesn't stop Renovate (it bumped past the pin comment twice: PR #626, PR #813). Second bump caused 16 days of silent backup failure | 2026-07-31 |
| An ignoreDeps entry only works if the depName matches EXACTLY | `ignoreDeps: ["synology-csi"]` did NOT stop Renovate — the actual depName for the image is `synology/synology-csi`. A wrong-named entry is silently ineffective; there is no warning. Verify by checking whether Renovate still opens PRs for the dep, and match the depName exactly as it appears in the PR title ("update **synology/synology-csi** docker tag"). Second instance of the "pin that doesn't pin" family (see the row below) | 2026-09-06 |
| A pin comment is not a pin — use ignoreDeps | "PINNED — do not bump" in a values.yaml comment does NOT stop Renovate. Any dep pinned for compatibility reasons must be in renovate.json `ignoreDeps` OR have an `allowedVersions` constraint. Otherwise the next Renovate run silently bumps it. Bit us on velero-plugin-for-aws (PR #813, 16-day backup outage) | 2026-07-31 |
| PrometheusRule can exist for months without loading (3 instances, 7 rules) | A PrometheusRule resource being present in the cluster does NOT mean Prometheus loaded it. The velero-alerts rule sat in the `velero` namespace missing the `release: kube-prometheus-stack` label for 198 days — `/api/v1/rules` showed zero velero rules the whole time, so backup-failure alerts never fired. **2026-09-07: found SIX more** — blackbox-exporter, log-pipeline, network, pi-cluster, slo, storage. Undervoltage detection and the whole SLO burn-rate framework had never evaluated. Rule groups 55→70 after the fix (PR #896). ALWAYS verify a new/moved PrometheusRule appears in `kubectl exec prometheus -- wget -qO- localhost:9090/api/v1/rules`, not just that `kubectl get prometheusrule` lists it. A written note has now failed twice — enforce it in CI (TODO F12) | 2026-07-31 |
| kubeadm upgrades RESET static pod manifests | `kubeadm upgrade apply` rewrites `/etc/kubernetes/manifests/*.yaml`, silently discarding local customizations. The 1.36 upgrade reverted `--bind-address=0.0.0.0` → `127.0.0.1` on kube-controller-manager AND kube-scheduler, killing their metrics scrape for 38 days. These files are host-level, NOT in git, so no drift detection catches it. After ANY kubeadm upgrade, re-verify static-pod customizations: `sudo grep bind-address /etc/kubernetes/manifests/kube-{controller-manager,scheduler}.yaml`. Keep timestamped backups in `/root/k8s-manifest-backups/` before editing | 2026-09-06 |
| A firing alert nobody reads == no alert | Distinct from the "rule never loaded" failure (2026-07-31). `TargetDown` fired correctly for 77 days on two blind scrape targets — the detection worked perfectly, the *attention* didn't. When reviewing cluster health, always enumerate firing alerts explicitly (`ALERTS{alertstate="firing"}`) rather than assuming silence means health. Consider routing high-signal alerts (TargetDown, KubeJobFailed) somewhere that demands acknowledgement | 2026-09-06 |
| Uptime Kuma /metrics uses Basic auth, not Bearer | Empty username + API key as password. A ServiceMonitor with `authorization.credentials` sends `Authorization: Bearer <key>` → HTTP 401. Use `basicAuth` with `username`/`password` SecretKeySelectors instead (secret needs both keys). Verify with: `wget --header="Authorization: Basic $(printf ':%s' "$KEY" \| base64)" http://<ip>:3001/metrics` | 2026-09-06 |
| Metrics port numbers drift under correct-looking comments | argocd repo-server metrics moved 8082 → 8084 across a chart bump. The default-ns NetworkPolicy still had 8082 commented as "ArgoCD repo-server metrics" (8082 is actually application-controller), so the scrape timed out for 77 days while the comment looked right. When a scrape target times out, check the port against the live Service (`kubectl get svc -n <ns> <svc>-metrics`), never the comment | 2026-09-06 |
| Chaos-mesh chaos-daemon has TWO ports (31766 HTTP, 31767 gRPC) | Documentation shows 31766 prominently but controller-manager uses 31767 for injection RPCs. NetworkPolicy allowing only 31766 lets HTTP metrics scrape work but silently breaks NetworkChaos and mode≠kill PodChaos — they get "unable to flush ip sets" errors. Any NetworkPolicy scoping chaos-mesh needs BOTH ports on the intra-namespace ingress + egress rules. Caught with the 2026-07-15 Wednesday chaos audit | 2026-07-15 |
| Chaos-mesh `Schedule.status.lastScheduleTime` is never populated | Despite Schedules firing correctly and creating child experiments, this status field stays empty in our chaos-mesh 2.8.3 deployment. Tools that key off it (like verify-chaos-week.sh v1) will show "never fired" even when experiments ran. Key off child experiment `creationTimestamp` via ownerReferences (or name-prefix as fallback) instead | 2026-07-15 |
| Chaos-mesh mTLS certs don't auto-rotate to daemon pods | The chaos-mesh CA is in `chaos-mesh-daemon-certs` + siblings. Chart upgrades that regenerate the CA don't automatically restart chaos-daemon pods to pick up new certs — you get `x509: certificate signed by unknown authority "chaos-mesh-ca"` errors on gRPC calls from controller-manager. Fix: `kubectl rollout restart daemonset -n chaos-mesh chaos-daemon` after any chart upgrade | 2026-07-15 |
| pod-kill PodChaos leaves `AllRecovered=False` permanently | Nothing to un-kill after the pod is dead — workload controller recreates fresh. Monitoring/verification logic that treats AllRecovered=False as failure will false-alarm on every pod-kill. Special-case pod-kill to check only `AllInjected=True` for a success verdict | 2026-07-15 |
| Chart hook Jobs need Gatekeeper-compliant `resources` + `podLabels` in values | Any Helm chart that spawns a pod via a hook Job (CRD upgraders, webhook cert generators, admission installers) will be denied by our `require-resource-limits` + `require-labels` constraints unless the chart values pre-fill both. kps chart v87.0.0's `crds.upgradeJob` needed both fixes (PRs #821 + #822) before it could even create a pod. Before any chart-major bump, grep the values.yaml for `image:` under a `Job`/`hook`/`upgradeJob`/`webhook` key and check that `.resources` and `.podLabels` are set — chart defaults are usually empty | 2026-07-16 |
| ArgoCD re-creates stuck hook Jobs from stale template during a Running operation | If a chart hook Job is failing admission (Gatekeeper deny, webhook reject) and you update values to fix it, the fresh values won't be picked up because the SYNC is still Running with the OLD render. Every `kubectl delete job` triggers immediate re-creation from the stale template. Recovery: `kubectl patch app <name> --type json -p '[{"op":"remove","path":"/operation"},{"op":"remove","path":"/status/operationState"}]'` → `kubectl patch job <name> --type=merge -p '{"metadata":{"finalizers":null}}'` → `kubectl delete job --grace-period=0 --force` → THEN trigger fresh sync | 2026-07-16 |
| Strimzi minors drop Kafka version support | strimzi-kafka-operator chart 1.0.x → 1.1.0 dropped support for Kafka 4.1.x. If the `Kafka` CR's `spec.kafka.version` is on an unsupported version, operator refuses to reconcile → app goes Degraded. Before any strimzi chart-minor bump: check the operator's release notes for `Supported Kafka versions` and bump the CR alongside if needed | 2026-07-16 |
| `gh pr list --author "app/renovate"` can silently under-report | Verified 2026-07-16: `gh pr list --author "app/renovate"` returned 0 open PRs while `gh pr list` (no filter) returned 16. Suspected case-sensitivity or API-side quoting bug. Fallback pattern that works: `gh pr list --json number,title,author --jq '.[] \| select(.author.login=="app/renovate")'` | 2026-07-16 |
| Single-replica Deployment + RWO iSCSI PVC needs `strategy: Recreate` | Default RollingUpdate deadlocks: new pod stuck ContainerCreating with Multi-Attach error (waiting for old to release the RWO volume), and the deployment controller won't kill the old until the new is Ready. Discovered 2026-07-16 when PR #732's localstack livenessProbe rollout stalled for 3+ hours. Fix: `spec.strategy.type: Recreate` — kills old first, then starts new. **Audit status (2026-07-26): both known candidates (localstack + uptime-kuma) confirmed on Recreate.** No other single-replica-Deployment-with-RWO-PVC workloads found. StatefulSets (loki, prometheus, trivy, falco-redis, etc.) don't have this issue because they use per-pod PVCs via VolumeClaimTemplates | 2026-07-16 / audited 2026-07-26 |
| Chaos-mesh `AllInjected`/`AllRecovered` conditions reset to `False` on completion | These parent-CR condition fields are NOT a running-total success signal — they only reflect the current transient state. Once records transition to `phase="Not Injected"` after recovery, both conditions flip back to False. Monitoring/verification logic that keys off `.status.conditions[].status` will mis-report completed clean runs as failures. Use record-level `.status.experiment.containerRecords[].injectedCount >= 1` (and same for recoveredCount) + event history (`Succeeded` vs `Failed` events) for the actual success signal. Caught 2026-07-22 when verify-chaos-week.sh v2 reported ❌ for 2/3 fires that had actually run perfectly | 2026-07-22 |
| Chaos-mesh Schedules have no `spec.suspend` field | Unlike batch/CronJob. To suspend, delete the Schedule resource or edit the cron. GitOps-safe way: comment out of kustomization + PR + let ArgoCD prune | 2026-07-12 |
| Chaos-mesh Schedules catch up on missed cron slots by default | `startingDeadlineSeconds: null` means "catch up ALL missed slots on recovery." Combined with a stateful workload target (pod-kill-prometheus), can cascade into iSCSI RO. Set `startingDeadlineSeconds: 60` on every Schedule so missed slots during downtime are silently dropped | 2026-07-13 |
| Chaos-mesh selector nodeSelectors + expressionSelectors is broken | Combining `nodeSelectors` with `expressionSelectors NotIn` returns "no pod is selected" silently (implementation quirk, not per K8s label-selector spec). Verified with both plain `NotIn` and `Exists + NotIn` combined. Use positive `namespaces:` allowlists for exclusion patterns | 2026-07-13 |
| PodChaos `mode: all` on a node selector is self-destructive | If chaos-mesh's own reconciler pods are on that node, they get pause-swapped and can't restore. 11-day self-lockup on 2026-07-01 to 2026-07-12. Use `namespaces:` allowlist limiting the blast radius to user-workload namespaces, OR `mode: fixed-percent` with small percentage | 2026-07-12 |
| ArgoCD `Synced + Progressing` persists silently | ArgoCD's built-in rules only fire on `Degraded`. Sustained Progressing (pods stuck RunContainerError, Jobs not completing) has no signal path unless you add one. `ArgoCDAppProgressing` alert (health_status="Progressing" for 1h) fills the gap | 2026-07-12 |
| argocd_app_info has separate health_status and sync_status labels | Sealed-secrets when the chart repo returns 404 shows `health=Healthy` (runtime fine) but `sync=Unknown` (can't render manifests to compare). Alerts for "app in questionable state" should use `or` across both label values | 2026-07-12 |
| `kubectl scale sts --replicas=0` can DELETE the PVC | A StatefulSet with `persistentVolumeClaimRetentionPolicy.whenScaled: Delete` loses its PVC on scale-down. The loki chart defaults `singleBinary.persistence.enableStatefulSetAutoDeletePVC` to **true** -- uniquely; write/ingester/compactor/indexGateway/bloom all default false. Our own `/cluster-shutdown` Step 2 therefore deleted `storage-loki-0` on every run. Fixed PR #1067. **Audit after any chart bump:** `kubectl get sts -A -o json` and flag any `whenScaled: Delete` | 2026-10-24 |
| `pvc-ro-remediator` fires every 2 minutes and will fight a shutdown | It mounts PVCs to repair RO mounts, so it re-attaches volumes mid-shutdown and can re-open an iSCSI session after you believe the NAS is clear. Suspend it (and `pvc-writability-prober`) before scaling anything down -- now Step 1b of `/cluster-shutdown` | 2026-10-24 |
| VolumeAttachment count is not proof the NAS is safe to power off | It is Kubernetes' bookkeeping, not the initiator state. The authoritative gate is `sudo iscsiadm -m session` on each node, expecting `No active sessions.` | 2026-10-24 |
| A gateway reboot sends iSCSI PVCs read-only | The nodes (VLAN 10) reach the NAS (VLAN 1) only through the UniFi gateway, so every gateway reboot stalls iSCSI. With open-iscsi's default `replacement_timeout = 120` the kernel fails queued I/O after 2 min and ext4 remounts RO. Three blips in 10 days were the gateway: firmware 5.1.33→5.1.34 (2026-10-28 17:50 UTC), a whole-network UniFi restart (11-04 12:39), firmware 5.1.34→5.1.35 (11-06 22:50, ~2.5 min outage, 5 PVCs RO). **Fix (2026-11-07, host config, not in Git):** `node.session.timeo.replacement_timeout = 300` on all 5 nodes -- `/etc/iscsi/iscsid.conf` (backup `iscsid.conf.bak-20261107`), every record via `sudo iscsiadm -m node -o update -n node.session.timeo.replacement_timeout -v 300`, and live sessions via `echo 300 | sudo tee /sys/class/iscsi_session/session*/recovery_tmo`. I/O now pauses for up to 5 min instead of failing. **Reapply on any rebuilt node.** Verify: `cat /sys/class/iscsi_session/session*/recovery_tmo` → 300. **Held 2026-11-10:** the 5.1.35→6.0.17 firmware reboot (22:04 UTC) dropped 9 iSCSI connections on 4 nodes (`detected conn error (1022)`); none timed out, 0 RO disks, no pod restarts. Also schedule UniFi firmware auto-updates to a quiet window | 2026-11-07 |
| Gatekeeper PDB always blocks the SECOND node drain | `minAvailable: 1` with 2 replicas: once one replica is evicted, the next drain stalls for the full timeout (2m30s on node02, 2026-10-24). Delete the PDB up front; ArgoCD restores it | 2026-10-24 |
| gitleaks flags an `--api-group` flag joined by `=` to a dotted API group as a generic API key | Writing that flag in its joined form with a dotted group name after it tripped `generic-api-key` (entropy 3.73) and blocked a docs commit twice -- once in the runbook, once in the row describing it. Use the space-separated flag form instead (Go flags accept both) rather than adding a gitleaks allowlist entry | 2026-10-24 |
| `pre-commit run --files` scans the STAGED version, not the working tree | It stashes unstaged changes first. A fix you just made to an unstaged file appears not to work -- the finding even quotes the old text. `git add` the file, then re-run | 2026-10-24 |
| `dpkg -l` counts removed packages unless you match `^ii` | `rc` means removed-but-conffiles-remain; the files are already gone. Counting `dpkg -l \| grep linux-image` produced a phantom "19 installed kernels / autoremove has never run" on 2026-10-24 when the real state was 3 `ii` and 16 `rc`, with `autoremove` removing 0. Always anchor on `^ii`, and cross-check with `ls /boot/vmlinuz-*` | 2026-10-26 |
| `apt-get upgrade` silently holds back a package that has been SPLIT | `upgrade` never installs NEW packages. `linux-firmware` was split into ~18 sub-packages (`-broadcom-wireless`, `-intel-*`, ...), so it sat in `apt list --upgradable` indefinitely while `upgrade` reported success. `dist-upgrade` resolves it -- gate on the dry-run showing `Remv == 0` before trusting it | 2026-10-26 |
| `linux-firmware` does NOT touch the Pi boot path | It writes only `/lib/firmware` and `/usr/share` (`dpkg -L` confirms). Pi boot lives in `linux-firmware-raspi`, `rpi-eeprom`, `rpi-eeprom-firmware`. Treating a `linux-firmware` bump as boot-risky is overcautious; it is device blobs (Broadcom wireless, GPU) | 2026-10-26 |
| Rolling reboots avoid the ztunnel XDS blackhole; full power cycles cause it | Confirmed 2026-10-26: five sequential drain/reboot/uncordon cycles produced zero target loss, because istiod stays reachable the whole time. The 2026-10-24 blackhole needed a simultaneous cold boot. Prefer rolling over cold whenever the choice exists | 2026-10-26 |
| A pull-through registry that is ALSO a push target must not use `prefix: "**"` | zot mirrors upstream images and receives our in-cluster builds. With `content: [{"prefix": "**"}]` on every upstream, a lookup for a LOCAL repo fans out to all four. On push the client HEADs the manifest first; zot misses locally, tries on-demand sync, every upstream fails, and it answers **503 instead of 404** -- which kaniko treats as fatal. List only the namespaces genuinely mirrored; anything unlisted is local-only and returns a clean 404. Fixed PR #1079 | 2026-10-27 |
| `severity: info` alerts are silently DROPPED in this cluster | AlertManager routes `severity="info"` to the **null receiver**. Only `warning` and `critical` reach email. Useful for deliberate no-op probes; a trap if you label a real alert `info` and assume it notifies | 2026-10-27 |
| `argo_workflows_gauge` has no per-workflow label | Only `phase`. Any PromQL alert built on it is cluster-wide, so it cannot distinguish which workflow failed — and a long-lived condition keeps `ArgoWorkflowFailed` permanently firing, masking the next genuine failure. For a specific condition, POST a distinct alertname to the AlertManager v2 API instead | 2026-10-27 |
| A latently-broken pipeline is invisible to failure-alerting, because nothing runs | The lifeonabike publish broke with the zot v2.1.22 bump on 2026-10-11 and surfaced only on 2026-10-27, when something finally merged. **Argo failure alerting was fine** -- `ArgoWorkflowFailed` fired ~4 min after the first failure and sat active in AlertManager. The gap is that no workflow is created when a pipeline is idle, or when a webhook/sensor has died, so there is nothing to fail. The signal that catches all three is **divergence**: `main` has moved but the deployed artifact has not. Do not reach for "add a failure alert" here -- verify one is not already firing first | 2026-10-27 |
| Collapsing `ALERTS` into firing windows needs explicit zeros, not gaps | A `query_range` over `ALERTS{alertstate="firing"}` returns points only while firing. Treating a gap as "still firing" produced a bogus "626 hours continuous" reading on 2026-10-27 that briefly looked like alert fatigue. Break the run on missing samples as well as on zero, or just read `startsAt` from the AlertManager API | 2026-10-27 |
| kps certgen image pin must be jkroepke >= 1.11.0 | Chart 92.13.1 added `secretType: kubernetes.io/tls`, making the certgen Job pass `--secret-type` -- a flag only in kube-webhook-certgen 1.11.0+. Our values pinned `registry.k8s.io/ingress-nginx/kube-webhook-certgen:v1.6.9`, a stale copy of a long-dead chart default (the chart has defaulted to jkroepke since at least 92.10.1). The hook CrashLooped with `unknown flag: --secret-type` and held all 92 kps resources OutOfSync while the app still read **Healthy**. Fixed PR #1075 | 2026-10-24 |
| external-dns v0.22.0 silently changed the default annotation prefix | Default moved from `external-dns.alpha.kubernetes.io/` to `external-dns.kubernetes.io/` with **no fallback**. All 18 annotations here (9 Ingresses) use the alpha form, so a v0.21->v0.24 bump would have stopped recognising every one. `--policy=upsert-only` makes it silent rather than loud: records are never deleted, so DNS keeps resolving from stale entries while the automation has quietly stopped. Pinned explicitly in PR #1070 | 2026-10-24 |
| ArgoCD "Synced + Healthy" routinely lies right after a chart bump | On 2026-10-24, argocd / loki / external-dns / synology-csi all reported Synced+Healthy while every one was still running the PREVIOUS image; kps reported `synced_revisions: 92.10.1` against a desired 92.13.1. A `argocd.argoproj.io/refresh: hard` patch was needed before any of them moved. Verify `status.sync.revisions` against the git SHA **and** the running container image -- never the status word | 2026-10-24 |
| A kps sync can wait forever on a hook object that does not exist | `status.operationState.message` read `waiting for deletion of hook /ServiceAccount/kube-prometheus-stack-crds-upgrade` -- but that ServiceAccount was already gone. Deleting the sibling `crds-upgrade` Job/ClusterRole/ClusterRoleBinding released it. Always read the FULL message: truncating at 90 chars hid which hook was blocking and sent me after the wrong one (the admission-create Job) | 2026-10-24 |
| After a full power cycle, ztunnel can lose XDS and silently blackhole pods on its node | ztunnel starts before istiod is reachable, logs `XDS client connection error ... tcp connect error` every 15s forever, and with no endpoint data **resets** inbound connections to every ambient-enrolled pod on that node. Pods report `Running 1/1`, ArgoCD reports `Synced + Healthy`, and nothing alerts -- the only signal is the Prometheus target count. Observed 2026-10-24 on control-plane: 2 of 98 targets down for ~12 min. **Restarting ztunnel alone is NOT enough** -- the destination pods must also be restarted to re-enroll. See the prose section below | 2026-10-24 |
| `$?` after a pipeline reports the LAST command's status | `apt-get upgrade ... \| tail -25; echo EXIT:$?` always prints `EXIT:0` because that is tail's status. Verify the real outcome by re-querying state (`apt list --upgradable`, `dpkg -l`), never by the exit code of a piped command | 2026-10-24 |
| ArgoCD `selfHeal` reverts a live `kubectl set env` / `set image` test within SECONDS | On 2026-10-29 a hypothesis test on localstack came back looking disproved, because the pod that returned still carried the env var I had just removed. Any experiment on a workload that ArgoCD owns must first suspend auto-sync (`kubectl patch application <app> -n argocd --type=merge -p '{"spec":{"syncPolicy":{"automated":null}}}'`) and re-enable it afterwards -- otherwise the result is about ArgoCD, not about the change | 2026-10-29 |
| LocalStack 4.14.0 is the LAST release that runs without a licence -- do not "update" it | With 2026.03.0 LocalStack merged the Community and Pro images into one. `localstack/localstack` and `localstack/localstack-pro` now point at the same product and require `LOCALSTACK_AUTH_TOKEN`; without it the container exits 55 with "License activation failed". Bumping to 2026.10.4 on 2026-10-29 took the service down (PR #1089, reverted by #1091). Confirmed it is the image not our config by also testing with `PERSISTENCE` removed and `SERVICES=s3`. It is back in renovate `ignoreDeps`; the 24 CRITICAL / 179 HIGH CVEs are an accepted risk, not a fixable one | 2026-10-29 |
| `htpasswd -bB` on a file with no trailing newline CONCATENATES onto the last line | The zot htpasswd was 66 bytes with no final newline, so appending a second user produced one corrupt three-field record (`admin:$2y$...puller:$2y$...`) and `awk -F:` still showed a single user. Always normalise first (`{ cat orig; echo; } > new`) and verify afterwards: line count, two colon-separated fields per line, and the pre-existing line byte-identical to the original | 2026-10-29 |
| zot `accessControl`: when several repository patterns match, the LONGEST one wins | So adding a more specific pattern (`lifeonabike/**`) OVERRIDES the `**` entry rather than adding to it -- which silently removes whatever `anonymousPolicy` the broad pattern was providing as a fallback. `defaultPolicy` is the "authenticated but matching no user-specific policy" tier, which is exactly what a pull-only credential needs | 2026-10-29 |
| A `namespace.yaml` can sit in a directory for months without ever being applied | `manifests/base/velero/namespace.yaml` was not listed in its kustomization's `resources`, and ArgoCD created the namespace itself via `CreateNamespace=true` -- bare, no labels. The file looked authoritative and had never had any effect. Found only because 12 of 13 PSA labels landed and velero's did not. Audit with: for each `namespace.y*ml`, grep its basename in the sibling `kustomization.yaml` (or the parent's, for `network-policies/*/`) | 2026-10-29 |
| NetworkPolicy ports are the POD's port, not the Service's | `web` exposes Service :80 targeting container :8080. Policy is evaluated after kube-proxy DNAT, so the rule must say 8080. Writing 80 produces a policy that looks right against the Service definition and drops every packet. **2026-11-15:** the prometheus-operator webhook rule in `default` had the same bug (443 vs 10250) and had never worked (#1147). Run `scripts/networkpolicy-port-audit.py` after any policy change | 2026-10-29 |
| A hostNetwork port scraped from another node needs a **ufw** rule on the nodes -- and the source is the NODE subnet, not the pod CIDR | Every node runs ufw with default deny incoming, and it is not managed by this repo (rules live in k8s-docs-n37 `docs/kubernetes/installation.md`). NetworkPolicy cannot help: hostNetwork pods (MetalLB speakers, kubelet, kube-proxy) are not governed by it. Signature: the target on the SAME node as Prometheus is up, every other node times out (`TLS handshake timeout` / `context deadline exceeded`). **2026-11-15:** MetalLB speaker metrics (9120, #1150) were 1/5 up. A first rule `from 192.168.0.0/16` matched nothing, because the Calico pool has `natOutgoing: true` and masquerades pod traffic to any non-pool address -- other node IPs included -- to the sending node's IP; `tcpdump` on node02 showed the SYN from 10.0.10.220. Working rule: `ufw allow from 10.0.10.0/24 to any port 9120 proto tcp`, on all 5 nodes | 2026-11-15 |
| Argo CD (3.x, ServerSideApply) reports **Synced** over stale CRs whose CRD marks `spec` atomic | argo-cd#27625. With `x-kubernetes-map-type: atomic` on `spec` (argo-workflows' minified CRDs: WorkflowTemplate, CronWorkflow, Workflow, ClusterWorkflowTemplate), the apiserver records argocd-controller as owning `f:spec: {}` only, and server-side diff's `removeWebhookMutation` reverts every subfield to live, so the diff is empty and selfHeal never fires. Signature: `status.sync.revisions` advances, `history[-1]` does not, live object stale. **2026-11-15:** both lifeonabike build templates kept `alpine/git:v2.54.0` after #1153 through a hard refresh. Fix: `argocd.argoproj.io/compare-options: IncludeMutationWebhook=true` on the app (#1169), verified by a live drift test. Check any new CRD: `kubectl get crd <name> -o json | jq '.spec.versions[].schema.openAPIV3Schema.properties.spec["x-kubernetes-map-type"]'` | 2026-11-15 |
| Uptime Kuma monitors several services at their INTERNAL ClusterIP, not their public URL | Its `lifeonabike.ca` / `www.lifeonabike.ca` monitors hit `http://web.lifeonabike:80` (`manifests/base/uptime-kuma/monitor-baseline-configmap.yaml`). A namespace NetworkPolicy that only admits ingress-nginx therefore leaves the site up and both monitors permanently red. Check that ConfigMap before writing any netpol for a monitored namespace | 2026-10-29 |
| `exec /pause: exec format error` on ARM64 means CHAOS MESH, not a fault | Chaos Mesh's `pod-failure` action works by swapping the target container's image for a pause image, and the one it uses is amd64-only -- so on these Pis the targets do not pause cleanly, they CrashLoopBackOff with exit 255 and `startedAt == finishedAt`. Signature: several UNRELATED workloads on ONE node, instant exit, self-recovering after the experiment's duration. Check `kubectl get podchaos -n chaos-mesh` and the experiment's `status.experiment.containerRecords`, which names the exact pods, BEFORE chasing containerd, disk or inodes (2026-11-01 cost all three of those guesses first) | 2026-11-01 |
| Blackbox SLO targets are invisible to a CRD search -- grep kps values.yaml too | When adding a NetworkPolicy to a namespace, searching ServiceMonitor / PodMonitor / Probe CRDs for in-cluster probers is NOT sufficient. blackbox's targets are a `static_configs` list in `manifests/base/kube-prometheus-stack/values.yaml` (`blackbox-availability-internal`). Missing blackbox in the lifeonabike netpol (#1087) took `probe_success` to 0 for 2.5 days and fired EndpointDown CRITICAL + both SLO burn alerts + SLOErrorBudgetExhausted -- while every public path and all 12 sitemap URLs returned 200, so live-traffic testing could not see it either. Fixed in #1105 | 2026-11-01 |
| After applying a NetworkPolicy, RE-READ the firing alert list -- not just app health | The 2026-10-29 review checked 38/38 Synced+Healthy and the public site, and never looked at alerts again after applying the policy. A severity=critical alert then sat unread for 2.5 days. App health and end-user reachability are both blind to a blocked internal prober | 2026-11-01 |
| Chaos Mesh schedules are UTC and had been colliding with the 06:00 health checks | `pod-failure-node04` ran `0 12 1 * *` (UTC) = 06:00 MT, the same minute as `cluster-healthcheck` (`0 6 * * *` America/Edmonton) AND the monthly `velero-backup-validation`. Three months of false ClusterHealthDegraded (2026-09-01, 10-01, 11-01, all 12:00:00Z), and worse: velero-backup-validation runs IN argo-workflows, inside the blast radius, so a chaos-killed verify step and a real backup failure were indistinguishable. Moved to `0 20 1 * *` (#1106). Any future move must avoid BOTH 12:00Z and 13:00Z -- 06:00 America/Edmonton is 12:00Z in summer, 13:00Z in winter | 2026-11-01 |
| The kps crds-upgrade hook wedge needs BOTH halves of the fix, and the Job may be alive | Symptoms rotate: `waiting for completion of hook /ServiceAccount/...` (a ServiceAccount can never complete), then `waiting for deletion of hook batch/Job/...`. Removing `/operation` lets the chain actually run; if it wedges again with resources queued, delete the COMPLETED crds-upgrade Job plus its ClusterRole and ClusterRoleBinding. On 2026-11-01 the 92.17.0 bump held 123 resources with the operator stuck on v0.94.1 until that was done. CAUTION: the chain cycles roughly every 2 minutes, so a single snapshot showing "Job absent" can be wrong -- re-check immediately before deleting, or you will kill a running Job | 2026-11-01 |
| A key absent from `helm show values` is NOT proof the chart dropped it | `helm show values` prints only keys that have DEFAULTS. sealed-secrets 2.22.0 appeared to have dropped `securityContext`, `controller` and `podDisruptionBudget` -- but 2.20.0 (then running fine) omitted all three too. Always diff the new version against the CURRENTLY DEPLOYED one before concluding a regression, and confirm with `helm template <chart> -f our-values.yaml` that the setting actually renders | 2026-11-01 |
| Renovate opens TWO PRs for one image spelled two ways | `alpine/k8s` appears unqualified in `argo-workflows/lifeonabike-build-workflow.yaml` and as `docker.io/alpine/k8s` in seven other files, so the 1.37.2 bump arrived as #1107 and #1108. Disjoint files, so both merge cleanly -- but normalising the spelling would halve the PRs. Same inconsistency class that makes upstream Falco's `k8s_containers` allowlist miss our registry-qualified images. **Fixed 2026-12-21 (#1352):** both workflows now use `docker.io/alpine/k8s`, and the Renovate rule matches both spellings | 2026-11-01 |
| Memory looks pinned at the limit (working set ~= limit), but nothing is OOMKilled | Check `container_memory_rss` before raising anything. For file-heavy workloads the working set includes page cache, which grows into whatever the limit allows: Prometheus showed 2040Mi of a 2Gi limit, then 2843Mi within 20h of the limit going to 3Gi, while RSS stayed ~1.2-1.45Gi. VPA sizes memory from the working set too, so its target for such pods is an upper bound | 2026-12-20 |
| Gatekeeper `container-limits` (2Gi) does not apply everywhere | It excludes argocd, kube-system, gatekeeper-system, calico-system, tigera-operator, istio-system, cert-manager and chaos-mesh. Their limits are choices. To let ONE workload exceed 2Gi, copy `container-limits-prometheus.yaml` (label-scoped constraint plus a NotIn on the general one), and merge the policy before the workload or the restarted pod is rejected | 2026-12-19 |
| Large pulls from zot (registry.k8s.n37.ca) fail after ~60s with `stream error ... INTERNAL_ERROR` (HTTP/2) or a partial body (HTTP/1.1) | zot's server command defaults `http.writeTimeout` (and `readTimeout`) to 60s when unset, as a deadline for the whole response. Ours is set to 10m (#1366). A slow reader (Trivy analysing while it streams) hits it; a fast pull does not. If a push of a big layer ever fails the same way, raise `readTimeout`. Envoy's `UPE` flag with a duration of ~60s on the lan-gateway points here | 2026-12-30 |

---

## Session Documentation Template

When documenting work, add to `.claude/notes/CURRENT.md`:

```markdown
### YYYY-MM-DD (Time of Day): Brief Session Title

**Completed Work:**
- Item 1
- Item 2

**Pull Requests:**
- **PR #XXX:** [Status] Description

**Issues Resolved:**
- Problem → Root Cause → Solution

**Current State:**
- What's deployed and working

**For Next Session:**
- Action items, pending work

**Files Modified:**
- List of changed files
```

---

## Architecture Overview

### Secrets Management
```
Sealed Secrets Controller (kube-system)
  └─ Decrypts SealedSecret CRDs at runtime

SealedSecrets in Git (8 total):
  ├─ manifests/base/unipoller/unipoller-sealed.yaml
  ├─ manifests/base/external-dns/cloudflare-sealed.yaml
  ├─ manifests/base/external-dns/unifi-sealed.yaml
  ├─ manifests/base/kube-prometheus-stack/alertmanager-smtp-sealed.yaml
  ├─ manifests/base/kube-prometheus-stack/snmp-exporter-sealed.yaml
  ├─ manifests/base/cert-manager/cloudflare-sealed.yaml
  └─ manifests/base/synology-csi/client-info-sealed.yaml

Bootstrap Secret (manual apply):
  └─ secrets/argocd-git-access.yaml

Helm-Managed Secrets (auto-generated):
  └─ kube-prometheus-stack-grafana
```

### Backup Strategy
```
Velero Schedules:
  ├─ velero-daily-argocd (1:30 AM) → argocd namespace → 30 days
  ├─ velero-daily-critical-pvcs (2:00 AM) → default, loki, trivy-system, falco → 30 days
  └─ velero-weekly-cluster-resources (3:00 AM Sun) → all namespaces → 90 days

Storage: Backblaze B2 (tested and validated)
```

---

## Efficiency Tips

1. **Parallel Tool Calls:** When multiple independent reads/searches needed, use parallel tool calls
2. **Use Task Tool for Exploration:** For code searches requiring multiple rounds, use Task tool with Explore agent
3. **Reference Line Numbers:** When discussing code, use `file_path:line_number` format for clarity
4. **Check Existing PRs:** Before creating new PR, verify previous PRs merged successfully
5. **Session Continuity:** Read `.claude/notes/CURRENT.md` at session start

### `kubectl auth can-i` is blind to aggregated API servers

`auth can-i` evaluates **Kubernetes RBAC only**. For any resource served by an
aggregated API server, that answer can be wrong in the permissive direction —
the extension apiserver applies its own authorization afterwards, and `can-i`
cannot see it.

Calico is the live example here. `calico-tiered-policy-passthrough` grants
`system:authenticated` full CRUD on `networkpolicies`/`globalnetworkpolicies`
in `projectcalico.org`, so `can-i delete` says **yes** for every identity in
the cluster. The actual request is refused:

    Forbidden: cannot delete globalnetworkpolicies.projectcalico.org
    in tier "default" (user cannot get tier)

The name says it: it is a *passthrough*. Real authorization is enforced on the
`tiers` resource by the Calico API server. This was mis-reported as a critical
cluster-wide RBAC hole on 2026-09-08 and retracted on 2026-09-09.

**Test authorization by attempting the operation, not by asking `can-i`.** A
safe probe is to target a NON-EXISTENT object and read the error:

    Forbidden  -> genuinely denied
    NotFound   -> authorized; the object simply does not exist

Always run the same probe as a known-authorized identity as a control —
without it you cannot tell a real denial from a malformed probe.

### `dig` against a public resolver does not test public DNS here

The UDR intercepts all outbound DNS on this network. Proof: `dig @192.0.2.1`
— an unroutable TEST-NET address that cannot possibly answer — still returns
results. Any `dig @1.1.1.1` is therefore answered locally and says nothing
about what is actually published.

On 2026-09-11 a dig-based leak test produced a convincing FALSE POSITIVE,
showing newly created internal-only records resolving "publicly" when they
were not published at all.

Use DNS-over-HTTPS, and always include a control name known to be public so a
broken query is distinguishable from a genuine NXDOMAIN:

    curl -s -H 'accept: application/dns-json' \
      "https://cloudflare-dns.com/dns-query?name=<name>&type=A" | jq .

### A grouped Renovate PR can silently downgrade

Merging a standalone version PR first leaves the grouped PR's other hunks
pointing at versions already superseded — and the diff still applies cleanly
and CI still passes.

2026-09-11: PR #958 took argocd to 10.9.0; the grouped "argocd ecosystem"
PR #955 still proposed 10.8.4. Merging it would have rolled ArgoCD back
two minor versions with nothing to flag it.

2026-10-11 saw the same shape again: PR #1033 took argocd to 10.10.2, and
GitHub still reported the grouped PR #1026 (10.9.7) as MERGEABLE. Renovate
had in fact rebased and dropped that hunk, but MERGEABLE describes textual
conflict, not whether the result is the version you want.

Merge standalone version PRs BEFORE grouped ones from the same group, then
re-read the group's diff against what is actually on main:

    gh pr diff <PR> | grep -E "^[+-].*targetRevision"

### bitnami/kubectl does not fit in 128Mi

Three separate components hit this in one week — cluster-healthcheck
`check-pods`, the Velero DR validation workflow, and the trivy compliance
reporter. The last is instructive: its memory scales with the number of
VulnerabilityReports, so it passed for months and then began failing as the
count grew, with no change to blame.

Measure before setting a limit. `/sys/fs/cgroup/memory.peak` from a probe pod
running the same commands takes two minutes and beats guessing — the
compliance reporter measured 147 MiB against its 128Mi ceiling.

### A StatefulSet can delete its own PVC on scale-down, and nothing tells you

`persistentVolumeClaimRetentionPolicy.whenScaled: Delete` means `--replicas=0` destroys the
claim. It is set by chart defaults more often than you would expect: the Loki chart enables
it for `singleBinary` only, while every other stateful component in the same chart defaults
to false.

The reason this is worth a section rather than a table row is the **failure shape**. Nothing
errors. On restart the StatefulSet recreates the PVC from its `volumeClaimTemplate`,
dynamically provisions a **brand new empty volume**, binds successfully, and the pod comes up
`Healthy`. ArgoCD reports `Synced`. No alert fires. The old volume is orphaned on the NAS.

What an operator actually sees is a green cluster with empty data, which reads as a retention
setting rather than data loss.

Two things made this survivable on 2026-10-24:

1. **`reclaimPolicy: Retain`** on the StorageClass, so the PV went `Released` instead of
   being deleted, and the LUN stayed on the NAS.
2. Noticing the **PVC count drop from 8 to 7** mid-procedure.

Recovery, while the PV is still `Released`:

```bash
kubectl patch pv $PV --type=json -p '[{"op":"remove","path":"/spec/claimRef"}]'   # -> Available
# then recreate the PVC with an explicit volumeName: $PV, matching the
# volumeClaimTemplate's size / storageClass / accessModes exactly -> Bound
```

On a `*-delete` StorageClass there is no recovery. Check the policy before scaling any
stateful workload to zero.

### ztunnel without XDS resets connections, and looks perfectly healthy doing it

After a full cluster power cycle, `ztunnel` on a node can come up before `istiod` is
reachable. It retries XDS every 15 seconds and never gives up:

```text
warn  xds::client  XDS client connection error: gRPC connection error connecting to
      https://istiod.istio-system.svc:15012: ... tcp connect error, retrying in 15s
```

With no XDS config it has no workload or endpoint data, so it **resets** inbound connections
to every ambient-enrolled pod on that node. From a client you see
`Connection reset by peer`, not a timeout — which looks like the destination is refusing,
not like a mesh fault.

**Everything reports healthy.** The affected pods are `Running 1/1`. Their ArgoCD apps are
`Synced + Healthy`. `kubectl get pods` is clean. ztunnel itself is `1/1 Running`. The only
visible symptom on 2026-10-24 was **2 of 98 Prometheus targets down** — which is why the
target count is worth checking explicitly after every restart, not just the app statuses.

Diagnosis that distinguishes it from a routing problem:

```bash
# Routing is FINE in this failure mode - confirm, then stop looking at L3:
#   BGP peers established, and the destination block is routed on the client node
kubectl exec -n calico-system <calico-node-pod> -c calico-node -- calico-node -bird-ready
ssh <client-node> "ip route show | grep <dest-pod-block>"

# The actual tell:
kubectl logs -n istio-system <ztunnel-on-dest-node> --tail=40 | grep -i xds
```

**The fix is two steps, and the first alone does nothing:**

```bash
# 1. restart ztunnel so it establishes XDS (look for "Stream established"
#    and "marking server ready")
kubectl delete pod -n istio-system <ztunnel-on-that-node>

# 2. restart the DESTINATION pods so istio-cni re-enrolls them against a
#    working ztunnel. Without this, connections still reset.
kubectl delete pod -n <ns> <pod>
```

Only pods in ambient-labelled namespaces and **not** on `hostNetwork` are affected, so the
blast radius on a control-plane node is small. Enumerate it with:

```bash
kubectl get ns -o json | python3 -c "
import json,sys
print([n['metadata']['name'] for n in json.load(sys.stdin)['items']
       if (n['metadata'].get('labels') or {}).get('istio.io/dataplane-mode')=='ambient'])"
```

### Keep Argo CD's deploy path out of the mesh

Argo CD deploys istiod, ztunnel, istio-cni and every NetworkPolicy and
AuthorizationPolicy. If its controller, repo-server or redis were meshed, a
broken mesh would also stop Argo CD from syncing the revert. Only
**argocd-server** is meshed (pod label via `server.podLabels`, 2026-11-17),
because the gateway → server hop carries session tokens. Do not label the
`argocd` namespace. Break-glass and `argocd --core` steps are in k8s-docs-n37
`operations/disaster-recovery.md` ("Service mesh (Istio ambient) failure").

### A check that turns errors into "OK" is worse than no check

`VAR=$(kubectl get ... 2>/dev/null || echo "")` followed by "empty means
healthy" reports OK when the API, RBAC or network fails. The daily
cluster-healthcheck did this in all five checks until #1227 (2026-11-17), and
its Gatekeeper check listed CRDs its SA couldn't read, so it never counted
anything. Capture the exit status, report a failed read as ISSUES with the
error, treat an empty result as suspicious, and print the count you checked.
Test both paths by impersonating the SA and an unprivileged one:
`kubectl --as=system:serviceaccount:<ns>:<sa>` via a PATH shim.

### ignoreDifferences hides drift; it does not stop a sync writing it

For charts that generate secrets on every render (Helm `genCA`/`randAlphaNum`, e.g.
chaos-mesh certs), `ignoreDifferences` keeps the app Synced but every sync still
applies the freshly rendered values. Add `RespectIgnoreDifferences=true` to
`syncOptions` so the live values are kept. Without it chaos-mesh got a new CA
under running daemons (2026-11-11), and that only surfaced a week later when
the controller restarted and nothing could inject (2026-11-18, #1228). Symptom:
"unable to flush ip sets", with x509 "unknown authority" in the controller log.
Fix in place: restart the side that still has the old certs.

### "Succeeded to publish" does not mean an event bus kept the event

On 2026-11-18 the argo-events NATS filestore went corrupt (`[WRN] Filestore
[default] indexCacheBuf corrupt record state`). From then on the event source
logged every publish as successful while the `default` stream stayed at
`first_seq 1, last_seq 0, messages 0`: the events were lost and no build ran.
Nothing alerted. Check the stream itself (port-forward 8222,
`/jsz?consumers=true`): messages/last_seq should move on a publish, and a
stream's last_seq must never go backwards (JetStream is persistent since #1171).
Restarting `eventbus-default-js-0` made NATS rebuild the index. Do not judge a
consumer by `num_waiting`: it flips 0/1 every 20-80 min on healthy consumers as
pull requests expire. A stalled sensor shows as `num_pending > 0` instead. Both
are alerted on since PR #1230 (`EventBusStreamWentBackwards`,
`EventBusConsumerStalled`).

### `ambient.istio.io/redirection: disabled` does not take a pod out of the mesh

istio-cni writes that annotation itself as status (`enabled` on every meshed
pod); setting it in a pod template does nothing. The Argo build workflows set it
in `podMetadata` with a comment saying it bypasses ztunnel, and their pods were
meshed all along: ztunnel logs "inpod::statemanager pod received, starting
proxy" for them, and their calls to meshed services carry
`src.identity=.../sa/argo-workflow`. Calls to non-meshed services (Zot, GitHub)
are passthrough either way, which is why it went unnoticed. To really opt a pod
out, label it `istio.io/dataplane-mode: none`. Found 2026-11-21 when the first
image-gate scan timed out on HBONE 15008 to trivy-server: the rules written for
"plain TCP on 4954" never applied (fixed by admitting argo-workflows on 15008
and the argo-workflow identity on 4954).

### An egress ipBlock for a LoadBalancer IP never matches from inside the cluster

A pod connecting to a MetalLB address (e.g. lan-gateway's 10.0.10.11) is DNATed
by kube-proxy to a backend pod IP before Calico evaluates egress policy, so
`ipBlock: 10.0.10.11/32` matches nothing, and the pod CIDR is usually in the
`except:` of the internet rule. Allow the backend pods by namespace + pod
selector instead. trivy-system had this for at least three weeks (ingress-nginx's
10.0.10.10 and then 10.0.10.11): no image on registry.k8s.n37.ca was ever
scanned, and nothing alerted because a missing report is not a failure (#1229).
Symptom from a meshed pod: "connection reset by peer" from the app, a 10 s
connect timeout with 0 bytes in the ztunnel log.
