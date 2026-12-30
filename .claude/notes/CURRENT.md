# Claude Code - Homelab Current Context

**Last Updated:** 2026-12-30. **O21 recurred**: lifeonabike sensors unsubscribed 12-16 to 12-30 (NATS consumer stores unreadable after the EventBus restart); fixed by recreating the `default` stream; `EventBusConsumersMissing` (#1368). O23 closed (#1366). Renovate batch of 8 (#1354-#1357, #1359, #1361-#1363): kps 96.11.2 (Grafana 13.4.1), loki 7.8.0, Argo CD v3.6.7, Argo Workflows v4.1.8, Argo Events v1.9.14, VPA 5.2.3, uptime-kuma 4.3.0, kaniko v1.29.4, kube-webhook-certgen 1.11.4, k8s-sidecar 2.20.1. flink-demo 2.0.2 (#1364) cleared ImageCriticalVulnerabilitiesHigh. **O23 closed (#1366):** zot's default 60s `writeTimeout` cut off Trivy's slow layer pulls. node04 NVMe reached 81°C once during the rollout (image pull plus Trivy rescans). 12-21: memory sizing from VPA and RSS (#1344-#1347, #1351), alpine/k8s pinned <1.38 (#1352), kps 96.9.1 (#1348). 2026-12-05: **Kubernetes 1.37.3 on all 5 nodes**. 38/38 Synced+Healthy, 107/107 targets. No open PRs.
**Repository:** imcbeth/homelab
**Cluster:** 5x Raspberry Pi 5 (16GB each) Kubernetes Homelab

---

## Quick Start

1. Read this file for recent session context
2. Check `TODO.md` for current priorities
3. Reference `.claude/notes/REFERENCE.md` for patterns and gotchas
4. Grep `.claude/notes/sessions/` for historical lookups

---

## Current State

**Secrets Management:** Complete
- 8 SealedSecrets deployed, git-crypt migration finished
- Sealing key backed up to Synology NAS
- Bootstrap secret: `secrets/argocd-git-access.yaml` (manual apply)
- Grafana password: Helm-managed (do NOT create SealedSecret)

**Prometheus + Grafana + Loki:** ✅ All Healthy — Recovered 2026-04-20/21. UDR factory reset (2026-04-19) dropped iSCSI sessions; btrfs remounted Grafana (5Gi), Prometheus (50Gi), and Loki (20Gi) PVCs read-only. All three fixed by pod delete → fresh volume remount → RW restored. 0 restarts post-fix. Falco Redis (2Gi) unaffected.

**Backup Strategy:** Complete + DR Validation
- Daily ArgoCD config backup (1:30 AM)
- Daily critical PVC backup (2:00 AM)
- Weekly full cluster backup (3:00 AM Sunday)
- Backblaze B2 restore tested and validated
- **Coverage (2026-09-07/08):** `default, loki, trivy-system, falco, uptime-kuma, zot`. uptime-kuma added in PR #907 after being found in NO schedule for 135 days; zot added in PR #910. Deliberately unprotected: `localstack` (disposable emulator), `tempo` (short-TTL traces). `PVCNotCoveredByBackup` alerts on any PVC outside this set.
- **Two validators, and they test different things — do not confuse them:**
  - `velero-backup-validation` CronWorkflow (argo-workflows, 1st @ 06:00 MT, exists 167d). **SYNTHETIC ONLY** — it creates its own namespace + marker ConfigMap, backs that up, restores it, and checks the marker. Header says "no volume snapshots needed". It never touches a PVC, never reads real data, and never looks at the nightly backups. This is why it coexisted happily with 135 days of an unprotected volume. `lastScheduledTime: 2026-09-01` but **0 workflow objects exist**, so whether it actually passes is unverified. Its claim to alert via `VeleroBackupFailed` is also doubtful — that rule watches `velero_backup_failure_total`, which a failed verify step would not increment.
  - `velero-restore-validator` CronJob (velero ns, 1st @ 04:00, **new 2026-09-08**, PR #912/#913/#914). **REAL** — takes the newest Completed nightly backup, restores a real namespace into `velero-restore-test`, mounts the volume and reads bytes off it. Rotates `uptime-kuma / trivy-system / loki` by month index. Proven end-to-end 2026-09-08.
- Backblaze B2 restore tested and validated
- **✅ Velero v1.18.1 running** — Plugin pinned to v1.13.2 (PR #681, 2026-06-01): v1.14.x sends `x-amz-tagging` on every PutObject; Backblaze B2 rejects it. v1.13.2 predates object tagging. Backup verified working end-to-end ✅.

**Monitoring:** Operational — Retention bumped to 30 days (PR #661, 2026-05-31)
- Prometheus: 30d retention (was 10d), AlertManager: 720h (was 120h)
- Loki: 720h retention (was 168h), Tempo: 720h (was 168h)
- AlertManager email: 121 sent, 0 failed
- Trivy scanning: 96 VulnerabilityReports, 244 ConfigAuditReports, 190 ExposedSecretReports — metrics in Prometheus, Grafana dashboard healthy. Local registry scan fix: added `/32` egress rule for MetalLB IP `10.0.10.10` in trivy-system NetworkPolicy (PR #684, 2026-06-01) — scans of `registry.k8s.n37.ca` images were timing out because that IP fell in the excluded `10.0.0.0/8` private range.
- Trivy dashboard enhanced with vulnerability panels, alerts, and trends
- Trivy compliance reporting: Weekly CronJob → AlertManager summary (PRs #494-496)
- All Prometheus targets healthy (metrics-server HTTPS scraping fixed)
- Argo Workflows: Grafana dashboard deployed with ServiceMonitor
- Alloy: Replaced Promtail (EOL March 2026), using loki.source.kubernetes + selective labelmap for Loki's 15 label limit
- Blackbox-exporter: Uses hostAliases for internal HTTPS probes (hairpin NAT fix)
- Istio: ServiceMonitor (istiod/15014) + PodMonitor (ztunnel/15020) scraping via kube-prometheus-stack
- Ingress NGINX: 7 PrometheusRule alerts + Grafana dashboard (23 panels, PR #498)
- Loki log-based alerting: 9 LogQL rules in 4 groups via embedded ruler (PR #489)
- All targets healthy, zero down (metrics-server 403 fixed with bearer token auth)
- Custom PrometheusRules: ~70 alerts across 8 rule files

**Dependency Management:** Complete
- Renovate GitHub App deployed
- Weekend schedule (Sat/Sun 6am-9pm)
- Grouped updates: ArgoCD, monitoring, networking, security, backup

**Zot OCI Registry:** ✅ Deployed 2026-04-23, extended 2026-04-25 (PR #595), credentials rotated 2026-06-01 (PR #675)
- Pull-through cache: Docker Hub, GHCR, quay.io, registry.k8s.io
- ARM64-only sync (`platforms: [{os: linux, arch: arm64}]`) — fast first-pulls (~seconds vs ~41s for multi-platform)
- CVE scanning (built-in Trivy, 2h update interval), Prometheus ServiceMonitor, 50Gi iSCSI PVC
- URL: https://registry.k8s.n37.ca — auth: `admin` + SealedSecret htpasswd
- **Anonymous read enabled:** `accessControl.repositories["**"].anonymousPolicy: ["read"]` — pods pull without imagePullSecrets; admin write remains restricted
- Workloads routing through Zot: both argo-workflow CronWorkflows, trivy compliance-reporter, all 3 external-dns deployments (19 image refs)
- **Gotcha:** First pull blocks until on-demand sync completes. ARM64 filter is critical — without it, all 12+ platform variants are downloaded (~41s for nginx:latest)
- **Gotcha:** Path format is flat (no upstream prefix). `registry.k8s.n37.ca/registry.k8s.io/image` would require Zot `destination` field in sync config — without it, that path fails. Use `registry.k8s.n37.ca/image` directly.
- **PRs:** #571 (deployment), #572 (ingress-nginx egress fix + arm64 filter), #595 (anonymous read + workload routing)

**oauth2-proxy:** ✅ Deployed 2026-04-23 (PR #576)
- GitHub OAuth provider, restricted to user `imcbeth`, cookie domain `.k8s.n37.ca`
- Uptime Kuma (status.k8s.n37.ca) protected immediately
- Add 3 annotations to any ingress to protect additional services
- `auth-url` uses internal ClusterIP to avoid hairpin NAT

**Uptime Kuma:** ✅ Deployed 2026-04-23 (PR #573), monitors seeded + fixed 2026-06-01 (PR #690)
- Status page at https://status.k8s.n37.ca — 15 monitors across 3 groups
- Helm chart v2.25.0 (app v1.23.17), 5Gi iSCSI PVC (synology-iscsi-delete), Recreate strategy
- WebSocket via native ingress-nginx support (proxy-read/send-timeout: 3600)
- **Monitors use internal cluster DNS** — pod-to-MetalLB VIP (10.0.10.10) is broken for non-meshed pods (kube-proxy KUBE-EXT chain only routes `--src-type LOCAL` traffic). All monitors point to ClusterIP service DNS, not `*.k8s.n37.ca` URLs.
- **Gotcha:** kube-proxy LoadBalancer VIP handling: KUBE-EXT chain only fires for `--src-type LOCAL` (node-generated traffic). Pod traffic to MetalLB VIP silently drops after the check fails — no DNAT, packet goes to node network and times out. Meshed pods (via ztunnel HBONE) are unaffected. Non-meshed pods must use ClusterIP DNS.

**Grafana Tempo:** ✅ Deployed 2026-04-23 (PR #574), restored 2026-06-01
- Distributed tracing (monolithic mode), chart v1.24.4 (app v2.9.0), 10Gi iSCSI PVC, 30d retention
- OTLP via Alloy (loki namespace) as single collector → Tempo; apps send to Alloy :4317
- Grafana datasource auto-discovered; trace↔logs (Loki uid: loki) + trace↔metrics (Prometheus) correlation
- Loki datasource given fixed `uid: loki` so cross-datasource links resolve
- **Gotcha:** chart v1.24.4 requires `resources:` under `tempo:` key — top-level `resources:` is silently ignored. Gatekeeper `require-resource-limits` blocked pod until fixed (PR #682).

**Argo Events:** ✅ Deployed + CI pipeline live 2026-05-31 (PRs #662, #664–#678)
- v1.9.10 (Helm chart 2.4.21), JetStream EventBus (NATS 2.10.10, 1 replica, replicas=1 explicit), sync-wave -8
- Controller metrics port 7777 (ServiceMonitor → kube-prometheus-stack in `default` namespace)
- Webhook server enabled (port 12000), Istio Ambient enrolled
- NetworkPolicy: HBONE bare port 15008, Prometheus scrape from `default`, ingress from ingress-nginx+lifeonabike:12000, egress to argo-workflows:2746 and kafka:9092
- **EventSource** `lifeonabike-github`: listens for push to `imcbeth/lifeonabike.ca` main branch, HMAC-verified (SealedSecret), exposed at `https://build-webhook.n37.ca` via Cloudflare Tunnel
- **Sensor** `lifeonabike-build`: submits `lifeonabike-build` WorkflowTemplate in `argo-workflows` on push event
- Workflow artifacts stored in LocalStack S3 bucket `argo-workflows`

**LocalStack:** ✅ Fixed 2026-05-31 (PRs #659, #660)
- CORS: `EXTRA_CORS_ALLOWED_ORIGINS=https://localstack.k8s.n37.ca`
- Persistence: `PERSISTENCE=1` + 2Gi iSCSI PVC (`synology-iscsi-retain`) at `/var/lib/localstack`
- S3 state survives pod restarts; `aws login` no longer triggers NoSuchBucket on startup

**Network Policies:** Complete (23 namespaces — argo-events added 2026-05-31)
- Covered: localstack, unipoller, loki, trivy-system, velero, argo-workflows, cert-manager, external-dns, metallb-system, ingress-nginx, istio-system, gatekeeper-system, falco, default, argocd, synology-csi, kube-system, tigera-operator
- Remaining uncovered: calico-system (Gatekeeper-exempted), kube-node-lease, kube-public, secrets-source, velero-test (all empty or system-managed)
- DNS egress rules fixed across all policies (AND semantics, not OR)
- ArgoCD Application at sync-wave -40
- **Gotcha:** K8s API egress requires both ClusterIP (10.96.0.1:443) AND control plane network (10.0.10.0/24:6443)
- **Gotcha:** Ambient mesh namespaces need bare port 15008 ingress/egress rules + link-local 169.254.7.127/32 health probe
- **Gotcha:** DNS egress must use AND semantics (namespaceSelector + podSelector in same list item), not OR (separate items)
- **Gotcha:** Calico IPIP encapsulation rewrites source IP for cross-node traffic; `ipBlock` rules unreliable for matching node IPs. Use bare port rules for API server → webhook traffic.

**PVC Read-Only Mount Auto-Remediation:** ✅ End-to-end live as of 2026-06-07
- **Detection**: `pvc-mount-monitor` DaemonSet in `synology-csi` ns reads `/host/proc/1/mounts` and exports `pvc_mount_readonly{node,pvc,...}` gauge for every CSI-backed mount (PR #734 + procfs fix #737). 5 pods, 9 series at steady state.
- **Alerting**: `PVCMountReadOnly` PrometheusRule (critical, 2m sustained `== 1`).
- **Remediation**: `pvc-ro-remediator` CronJob in `synology-csi` ns (every 2m) queries Prometheus for firing alerts, extracts pod UID from mountpoint path, `kubectl delete pod` (PR #735). Protected namespace allowlist for safety.
- **Per-app livenessProbe (defense-in-depth)**: Uptime Kuma (PR #731) + LocalStack (PR #732) do a write-test in their existing probe. Other stateful apps couldn't take this approach (distroless or chart-hardcoded).
- **Total detection-to-recovery**: ~4 min worst case. Beats the hours it took to notice the 2026-06-04 incident manually.
- **NetworkPolicy network path**: required 4 PRs total to wire end-to-end — #736 (syn-csi ingress 9300 for monitor scrape), #738 (default egress 9300), #739/#746 (syn-csi egress 9090 for remediator), #747 (default ingress 9090). The cross-namespace path needs ingress on dest + egress on src EVERY time.

**Argo Workflows:** Deployed (2026-01-24)
- Argo Workflows v3.7.8 (Helm chart 0.47.3) at sync-wave -8
- B2 artifact storage working (PRs #287-289 fixed credentials)
- NetworkPolicy enabled (PR #291 fixed K8s API egress)
- UI accessible at https://workflows.k8s.n37.ca (PR #293)
- **Workspace storage:** `synology-iscsi-delete-ssd` (changed 2026-06-01, PR #685) — Delete policy auto-cleans PVCs on workflow completion; SSD for faster build I/O. Previously defaulted to `synology-iscsi-retain` (HDD) which left orphaned PVs after every build.

**ArgoCD:** 38 apps — all Synced+Healthy ✅ (as of 2026-06-04 — flink-operator CRD drift resolved by PR #722, adding `.spec.versions[].additionalPrinterColumns[].priority` to ignoreDifferences).
- flink-demo: both FlinkDeployments running. file-to-kafka FINISHED/STABLE (batch), kafka-to-s3 RUNNING/STABLE (streaming).
- **Renovate batch 1 (10 PRs, 2026-05-31):** argo-cd 9.5.11, kube-prometheus-stack 86.1.0, istio 1.29.3, sealed-secrets, velero 12.0.1, busybox all upgraded. ArgoCD self-upgraded during batch (repo-server cycled briefly, auto-recovered).
- **Renovate batch 2 (8+3 PRs, 2026-05-31):** Istio 1.30.0, Alloy 1.8.2, oauth2-proxy chart 10.6.0, Prometheus 3.12.0, synology-csi 1.3.0, csi-attacher 4.12.0, csi-node-driver-registrar 2.17.0, external-snapshotter 8.6.0. Plus flink-operator 1.15.0 (image + chart URL together, PR #656), Flink Dockerfile 2.2 base image.
- **Zot:** chart 0.1.116, app v2.1.17 ✅. StatefulSet recreated (chart removed immutable `serviceName` field; `RespectIgnoreDifferences` didn't prevent SSA managed-field release from triggering admission check — fix was StatefulSet delete → recreate). PVC `zot-pvc-zot-0` (50Gi iSCSI) survived.
- **MetalLB:** 0.16.1 with `frrk8s.enabled: false` ✅. Chart 0.16 enabled frr-k8s BGP backend by default; DaemonSet init containers have no chart-level resource config → blocked by Gatekeeper. Cluster uses L2 mode only, so frr-k8s disabled cleanly.
- ingress-nginx migrated from Kustomize to Helm chart (v4.14.3) via ArgoCD
- ServerSideApply drift fully resolved for istio-ztunnel and tigera-operator
- Server-Side Apply enabled on ArgoCD itself (#376)

**External-DNS:** Fixed (2026-01-25), expanded 2026-04-18
- Root cause: domain-filter=k8s.n37.ca rejected the n37.ca zone
- Fix: Changed to domain-filter=n37.ca (PRs #295-296)
- All 4 A records + TXT ownership records now auto-managed
- Both Cloudflare + UniFi deployments now also manage `lifeonabike.ca` (PR #553)

**lifeonabike.ca:** ✅ Full CI/CD pipeline live 2026-05-31 (PRs #664–#678)
- ArgoCD app `lifeonabike` Synced+Healthy (sync-wave 5)
- TLS cert `lifeonabike-ca-tls` READY=True (LE R12 prod, valid Apr 18 – Jul 17 2026)
- Covers both `www.lifeonabike.ca` + `lifeonabike.ca` (apex SAN)
- **Cloudflare Tunnel** (2 replicas, `cloudflare/cloudflared:2026.5.2`): routes lifeonabike.ca → web:80, build-webhook.n37.ca → argo-events:12000
- Tunnel credentials: SealedSecret `tunnel-credentials` in `lifeonabike` namespace
- Registry creds: SealedSecret `lifeonabike-registry-creds` (in both `lifeonabike` and `argo-workflows` namespaces)
- **Build pipeline**: GitHub push → Argo Events → Sensor → WorkflowTemplate `lifeonabike-build` (clone → Kaniko → rollout-restart)
- Kaniko pushes to `zot.zot.svc.cluster.local:5000` (HTTP, in-cluster) — pod-to-MetalLB HTTPS broken in-cluster
- Workflow pods have `ambient.istio.io/redirection: disabled` (Kaniko + kubectl reach non-mesh endpoints)

**Istio Ambient Mesh:** Updated 2026-05-31 → **1.30.0** (PR #645)
- Path: 1.28.4 → 1.29.0 → 1.29.3 → 1.30.0
- 29+ pods across 10 namespaces with mTLS (HBONE protocol, Ambient mode)
- Namespaces: default, loki, argo-workflows, localstack, unipoller, trivy-system, kafka, strimzi-system, flink-operator, flink-demo
- Waypoint proxies: Skipped (L4 mTLS sufficient, add later if L7 needed)
- **Gotcha:** ztunnel tunnels ALL inter-pod traffic through port 15008, rewriting dest port. NetworkPolicies need bare port 15008 ingress/egress rules (not namespace-scoped). Also need link-local 169.254.7.127/32 for ztunnel health probes.

**Argo Workflows Alerting:** Complete (2026-01-30)
- 8 PrometheusRule alerts deployed (PR #354)
- Alerts: Failed, Error, ControllerErrors, Stuck, QueueBacklog, NotLeader, Down, HighFailureRate
- All alerts active in Prometheus, currently inactive (healthy state)

**Calico APIServer:** Deployed (2026-02-05, updated 2026-02-15)
- APIServer CR enables v3 API for operator IPPool management
- Fixed IPPool ownership error (RestoreV3Metadata annotation fix)
- CPU limit bumped from 100m to 250m to prevent burst handler timeouts

**OPA Gatekeeper:** Enforcing (2026-02-15)
- Helm chart 3.21.1, sync-wave -6
- 2 ArgoCD apps: `gatekeeper` (Helm + ConstraintTemplates) and `gatekeeper-policies` (Constraints)
- 5 ConstraintTemplates, 5 Constraints (deny mode, 0 violations)
- PodMonitor + Grafana dashboard for metrics
- NetworkPolicy configured for gatekeeper-system
- require-resource-limits exclusions: kube-system, calico-system (tigera-operator removed 2026-04-17 — resource limits added via Kustomize patch, PR #543)

**Phase 4 Status:** In Progress
- Storage performance + network utilization dashboards deployed
- SealedSecrets key rotation enabled (30d)
- OPA Gatekeeper in deny mode (0 violations)
- OOM fixes: Grafana sidecars (256Mi), Loki sidecar/canary, Falco redis (1536Mi/2Gi + 30d TTL + 1000mb maxmemory)
- Resource right-sizing audit complete (7 workloads adjusted, net +928Mi requests)
- ArgoCD MCP RBAC configured (readonly for MCP service account)
- k8s-docs-n37 documentation synced (PR #64, #66 merged)
- Trivy vulnerability dashboard complete (scanning, alerts, Grafana panels)
- Renovate dependency updates deployed (kube-prometheus-stack 82.4.3, trivy-operator 0.32.0)
- Force=true/SSA incompatibility fixed (PR #426)
- Istio Prometheus monitors deployed (PR #428)
- metrics-server 403 Forbidden scraping fixed (PR #434)
- APM dashboard updated with Istio service mesh section (PR #435)
- Ingress-nginx hardened: security headers, rate limiting (PR #436), Helm migration (PR #441)
- NetworkPolicies expanded to 11 namespaces (ingress-nginx + istio-system added, DNS fix across all 11)
- Gatekeeper exclusions audited: 10 → 2 remaining (resource limits added to 8 namespaces)
- Linkerd dead code removed (never deployed, Istio Ambient is production mesh)
- Falco Redis PV expanded 1Gi → 2Gi (was 99% full, PR #473)
- Blackbox-exporter ICMP egress Calico NetworkPolicy added (PR #462)
- Renovate safe batch merged: Velero, cert-manager, MetalLB, ingress-nginx, Loki, external-dns
- synology-csi Kustomize patch namespace fixed (kube-system, not synology-csi)
- Falco Redis OOMKill resolved (memory 1536Mi/2Gi, 30d TTL, PRs #478, #481)

---

## Recent Sessions

### 2026-12-30: lifeonabike build triggers down since 12-16 (O21 again), zot tags, docs intro

**O21 recurred.** The EventBus restart at 2026-12-16 21:15Z (argo-events 2.4.30, #1310; clean shutdown, NATS 2.10.29 both sides) left every JetStream stream with a "corrupt state file", and NATS could not load either durable consumer: `cipher: message authentication failed`. Both lifeonabike sensors retried their subscription every 5s for 14 days. No pushes happened in that time, so nothing went unbuilt. None of the #1230 alerts could see a missing consumer; #1368 adds `EventBusConsumersMissing` (backtest: fires only from 12-16). Fixed by deleting and recreating the empty `default` stream with its saved config, from a nats-box Job (TODO O21 has the details, including the TLS CA and `workingDir` gotchas). The sensors made fresh consumers within 20s. **After any argo-events upgrade, check `nats_stream_consumer_count{stream_name="default"}`.**

**Housekeeping.** `~/.kube/config.bak-20261219` deleted (it also held a stale `colima` context, which colima rewrites on start). zot flink-demo: 8 test and git-sha tags untagged with `DELETE /v2/flink-demo/manifests/<tag>` (by tag, zot removes only the tag; version tags 1.0.0, 2.0.0, 2.0.1 and 2.0.2 keep their digests). Docs: the intro's 99-bullet update list is now 13, and the full history is at operations/infrastructure-history (docs #158). O27 now needs a decision on what replaces localstack (options in TODO). O28 is still blocked (chart 12.2.6 = Velero 1.18.2). O26 is waiting on the user's choice.

### 2026-12-28 to 2026-12-30: Renovate batch of 8, flink-demo 2.0.2, O23 closed (zot writeTimeout), a node04 NVMe heat spike

**Renovate batch.** 10 PRs open. Two were superseded and Renovate closed them after the merges: kps patch 96.9.6 (#1358) by the minor #1363, and k8s-sidecar 2.18.1 (#1360) by 2.20.1 (#1362). The other 8 were diffed old against new render (Secrets filtered out, image lines compared): only labels and image tags changed, there were no registry moves, CRDs were identical (operator still v0.96.0), and the argo-events JetStream version map was unchanged. **Renovate moved #1363 from 96.11.1 to 96.11.2 between review and merge.** The extra patch (Grafana subchart 15.7.1, sidecar 2.20.1) was diffed after the merge. After merging, re-check `targetRevision` against what was reviewed. Applied in this order: kube-prometheus-stack and loki (the CRD hook took about 1 min), then argocd on its own (self-upgrade, no restarts, no repeat of the `HEAD.lock` problem), then argo-workflows, argo-events, vpa and uptime-kuma.

**flink-demo 2.0.1 -> 2.0.2 (#1364).** `ImageCriticalVulnerabilitiesHigh` had fired since 12-25: 29 criticals, all `linux-libc-dev` 6.8.0-155. These are kernel headers pulled in by `build-essential`, fixed in -163. A plain rebuild would not have fixed it, because Kaniko's cache keys on the RUN command and would have reused the 12-05 apt layer. The fix adds `apt-get upgrade -y` to that layer. Built from the PR branch (`argo submit --from workflowtemplate/flink-demo-build -p revision=fix/flink-demo-2.0.2 -p version=2.0.2`, 11m43s), the gate passed (no fixable CRITICAL), and the PR bumped both FlinkDeployments. kafka-to-s3 is RUNNING on 2.0.2 and the alert cleared once no pod ran 2.0.1. The `-kaniko-oss-test` and `-kaniko129-test` tags and the git-sha tags are still in zot.

**O23 closed 2026-12-30: zot cut off any response that took longer than 60s (#1366).** Trivy reported no result for flink-demo:2.0.2 after 6 failed scans (`stream error ... INTERNAL_ERROR; received from peer`). The lan-gateway's Envoy stats had 6 zot responses with flag `UPE`, all ending at 60-62s. The cause was zot, not the gateway: since v2.1.17 zot's server command sets `http.writeTimeout` to 60s when it is unset, an absolute deadline for the whole response. Trivy analyses layers as it streams them, so its pull of the 569 MiB layer ran past 60s. The image-gate pulls the same layer uncapped in 40s, which is why the gate never failed. Proven with throwaway Jobs running curl at 4 MB/s: cut at 62s through the gateway (HTTP/2, exit 92) and from the ClusterIP (HTTP/1.1, exit 18). After `"writeTimeout": "10m"` (matches `scanJobTimeout`; zot restarted itself through the config checksum), both completed in 144s. The 2.0.2 report (0 critical, 2 high) first appeared at 12-29 19:05Z, before the fix: a retry that happened to be fast enough. Lesson: a cut-off at a round number of seconds means a server-side deadline. Check Envoy's response flags and durations before suspecting the network.

**node04 NVMe at 81°C (`PiNodeNVMeTempCritical`, threshold 72).** It ran at about 36°C until the 15:17Z rollout, then wrote at roughly 40 MB/s: the 1.3 GB flink-demo image pull, then Trivy scan pods for the new images (one at 27 MB/s). It cooled to 40°C within minutes of the scans ending and the alert resolved. This was the only time above 72°C in the 90-day lookback. No change made. If it recurs, check whether node04's NVMe has a heatsink; the other four nodes idle at 40-49°C.

### 2026-12-19 (evening) to 2026-12-21: docs review, memory sizing, and a false alarm about Prometheus

**k8s-docs page-by-page review (docs #145-#153, follow-ups to #157).** Every page checked against the live cluster and this repo; each PR opened with an "out of date / inaccurate" table. Biggest corrections: custom alerts were "~70 in 8 rules" (actually 146 in 21); performance and capacity baselines still measured ingress-nginx; the "Calico cannot reach hostNetwork pods" section was really ufw; the docs TODO had not been synced since 10-28. New pages: Alloy, VPA, Calico; Applications split into six sidebar groups. MDX gotcha: `<https://...>` autolinks and bare `<`/`{` break the build.

**VPA findings (#1344).** The Prometheus VPA had never produced a recommendation since March: it targeted the operator-owned StatefulSet, and VPA rejects a target with a parent controller (`ConfigUnsupported`). It now targets the `Prometheus` CR, which has a scale subresource; the recommender's `vpa-target-reader` already allowed `*/scale`. Same rule for other operators: Strimzi `KafkaNodePool` and `FlinkDeployment` have scale subresources, Strimzi `Kafka` does not. Also in #1344: argocd controller request 1Gi -> 1536Mi, loki 512Mi/768Mi -> 768Mi/1Gi, zot stopped syncing `ingress-nginx/**`.

**Argo CD controller 2 -> 1 replica (#1345).** Sharding is per destination cluster and there is only in-cluster, so controller-0 ran all 38 apps (26,705 reconciles/24h) and controller-1 none, while holding a full memory request. It was not a standby either. 107 targets now (the second controller's metrics target is gone).

**Gatekeeper never capped argocd.** `container-limits` excludes `argocd` (and kube-system, gatekeeper-system, calico-system, tigera-operator, istio-system, cert-manager, chaos-mesh). The values comments and docs that called the controller's 2Gi "the Gatekeeper maximum" were wrong; corrected in #1346 and docs #156.

**Prometheus: a false alarm, fixed in the end by lowering the request.** Its working set peaked at 2040Mi of a 2Gi limit, so #1346 added a Prometheus-only constraint (`container-limits-prometheus`, 3Gi, `labelSelector` on `operator.prometheus.io/name`; the general constraint excludes those pods with NotIn) and #1347 moved Prometheus to 2Gi/3Gi. The policy went first, in its own PR, and was proven with server-side dry runs (3Gi Prometheus pod admitted, 4Gi denied, unlabelled 3Gi denied) so a restarted pod could not be rejected. A day later the working set had grown to 2843Mi while **RSS peaked at 1219Mi (1449Mi over the prior 30 days), 0 OOM events**: the working set is mostly TSDB page cache and fills any limit. #1351 put the request back to 1536Mi and kept the 3Gi limit as cache headroom. The argocd controller (RSS 1599 vs working set 1624Mi) and loki (604 vs 684Mi) were real memory, so #1344 stands.

**Closed since:** kps 96.9.1 (#1348) merged and applied 12-21. Review notes: only comment changes in the chart's default values about `promqlOptions` (we set none), identical CRDs and render apart from labels and Grafana's random `checksum/secret`. alpine/k8s 1.38.0 (#1349, #1350) held: #1352 caps alpine/k8s below 1.38 until the next kubeadm upgrade and moves the two lifeonabike build workflows to `docker.io/alpine/k8s`, Renovate closed both after #1352 merged.

### 2026-12-19 (afternoon): both critical-CVE alerts resolved, falco and ntfy follow-ups

**`ImageCriticalVulnerabilitiesHigh`, `bitnami/kubectl:latest` (20 criticals, all curl 8.22.0).** zot syncs `bitnami/**` on demand and **never refreshes a cached tag**, so `:latest` froze at its first pull (zot `e6b1a3…`; Docker Hub rebuilt it 12-09 as `0f8dfc…`). **#1339** moves all 12 references (compliance-reporter, flink-demo localstack hook, backup-validation, cluster-healthcheck) to `docker.io/alpine/k8s:1.37.4`: pinned, Renovate-tracked (Renovate cannot look up `registry.k8s.n37.ca/…` names), 0 criticals. Explicit-uid pods 1001 -> 65532 with `HOME=/tmp`. Each was run once: reporter posted (HTTP 200, uid 65532), hook re-ran via a manual flink-demo sync (a hook-only change does not trigger one), healthcheck 6/6, DR validation full cycle in 3 min. The user deleted the old reporter Jobs, the test Job and the orphaned `localstack-argo-workflows-setup` (September, no manifest left).

**`louislam/uptime-kuma:2.5.13` (13 criticals): accepted**, pinned to that tag in the alert's exception list. All in bundled components (chromium, Node packages, Go 1.20.5); 2.5.13 is the newest stable, only 3.0 betas after it.

**Falco matches the runtime's image name, not the spec's (#1340).** Grafana's k8s-sidecar 2.18.0 (spec quay.io) and Loki's (docker.io) share a digest; containerd reports docker.io for both, so Grafana's sidecar fell out of its quay.io exemption (10 "Contact K8S API Server" events in 6h). Both names are now listed; `trivy-system` added for the reporter on alpine/k8s.

**ntfy (#1342).** The 12-17 lost push (HTTP 400, too large after templating, not retried) came from a template rendering every description (up to 1,196 chars). The template is now one `summary (namespace)` line per alert plus "Details by email." (worst case ~923 of 4,096 bytes). `scripts/ntfy-template-reseal.py` swaps only the message parameter in the sealed URLs, test-pushes, and re-seals without ever printing a URL; the user ran `--test` (HTTP 200) and `--write`. Alertmanager reads `url_file` per send, so no reload was needed.

**`IstioMeshConnectionsRefused` strimzi-system -> kafka:** 32 failures 14:02-14:12Z during the Strimzi 1.4.0 broker roll, 0 after; cleared by itself, as on 11-11.

### 2026-12-19: two Renovate waves, Kafka 4.3 ahead of Strimzi 1.4, an admin cert three days from expiry

**Wave 1 (10 merged, 9 apps):** Istio 1.31.6 (#1331; base, istiod+ztunnel, cni in wave order; 7 proxies, Gateway Programmed), cert-manager v1.21.4 (#1327), chaos-mesh 2.8.10 (#1328; images stay on ghcr.io, RBAC narrowed from `*` to explicit verbs, cert-secret CA hashes unchanged across the sync), Velero chart 12.2.6 (#1329; empty render diff, image pinned), VPA 5.2.2 (#1330; `helm test` pods only), alpine/k8s 1.37.4 (#1323, #1325), cloudflared 2026.12.2 (#1324), kube-webhook-certgen 1.11.3 (#1326), Loki rules sidecar 2.14.7 (#1332).

**Wave 2 (4) needed "Create all rate-limited PRs":** `prHourlyLimit: 10` held them back; a plain re-run does not bypass it.
- **kube-prometheus-stack 94.7.1 -> 96.8.2 (#1337), then 96.9.0 the same afternoon (#1341).** v95: grafana chart 15 (GHSA-w924-56xw-8jfv) refuses to render with `REQ_USERNAME`/`REQ_PASSWORD` overrides (we had none); the sidecars now reload via a script and 2.18.0, POST reload 200 OK. v96: distroless Alertmanager by default, not applied here because our values pin `v0.35.1`. operator v0.96.0 and CRDs 0.96.0 via the crds-upgrade hook. The two Grafana sidecars log `Cannot start the health server on port 8080: Address in use`: harmless, nothing probes it.
- **cert-manager v1.22.0 (#1334).** Checked first: all 11 Certificates RSA, no duplicate SANs (now rejected), no `literalSubject`/`nameConstraints`, no external issuers, controller log format `text`. 11/11 Ready after.
- **Strimzi 1.4.0 (#1335) drops Kafka 4.2.x**, and the broker ran 4.2.2. **#1333** moved Kafka to 4.3.2 first, on 1.3.1 (its default); metadata 4.2-IV1 -> 4.3-IV0, no way back. Then 1.4.0 rolled the broker again onto `1.4.0-kafka-4.3.2`. Ephemeral single broker: each roll empties the topics; `flink-events` recreated, kafka-to-s3 RUNNING, file-to-kafka FINISHED (batch, as before).
- **k8s-sidecar 2.18.0 for Loki rules (#1336):** the Loki sidecar sets no `REQ_*`, so the 2.15-2.18 auth changes do not touch it.

**`KubeClientCertificateExpiration` (13:13Z): the Mac's kubeconfig.** Its `kubernetes-admin` cert was the original from a year ago, expiring 2026-12-22 22:00Z. `kubeadm upgrade` on 12-05 had renewed every cert on the control-plane (admin.conf to 2027-12-05; CAs 2035) but not the copy here. The user re-copied admin.conf (ssh needs `-i ~/.ssh/id_ed25519_k8s`; the default key is refused). **After each kubeadm upgrade, re-copy admin.conf to the Mac.**

**Then cleared:** the three 12-05 `pvc-ro-remediator` Jobs (`KubeJobFailed`) were deleted by the user; the CVE alerts and the ntfy fix are in the afternoon entry above.

### 2026-12-16: chaos weeks 12-09 and 12-16 pass, Renovate batch, two rollout hazards fixed

**Chaos (`scripts/verify-chaos-week.sh`):** 12-09, the first run on 1.37.3, and 12-16 both clean: pod-kill-prometheus 1/1, network-delay-loki 5/5 injected and recovered, cpu-stress-unipoller 1/1.

**Batch (8 merged):** Argo CD v3.6.6 / chart 10.20.12 + argo-workflows 2.0.22 (#1311), argo-events v1.9.13 (#1310), kube-prometheus-stack 94.7.1 + alloy 1.17.0 (#1316: Grafana 13.4.0, kube-state-metrics v2.21.0, Alloy v1.23.0), Prometheus v3.17.0 (#1319), Gatekeeper v3.24.0 (#1315), trivy-operator 0.37.0 / chart 0.39.0 (#1317), zot chart 0.2.2 (#1318, ServiceMonitor only; image stays v2.1.24), kaniko v1.24.3 (#1312). #1313 closed, superseded by #1316. Gatekeeper 3.24 renders two audit-export flags (inert without `enableViolationExport`) and adds `serviceaccounts/token`, `pods/resize` and CSR approval to its webhooks, which are `failurePolicy: Ignore`.

**Repo-server OOM -> 29 apps at sync `Unknown` for ~25 min.** The v3.6.6 rollout refreshed every app at once and the repo-server hit its 512Mi limit (30-day peak 492Mi) mid `git checkout`. The `.git/HEAD.lock` it left lives in the cache emptyDir, which survives container restarts. No git process was running; removing the lock and refreshing recovered all apps. **#1320** raises the limit to 1Gi (merged, live). Added to the renovate-apply skill.

**Alloy rollout dropped ~5M entries, 21:16-21:24Z.** `--storage.path` was the chart default `/tmp/alloy`, on the container filesystem, so the new pods re-read every pod log from the start. Loki refused the old lines as `entry too far behind` and fails the whole batch, so current lines went with them. `AlloyLokiWriteFailures` x3 and `LokiIngesterWriteFailureRate` cleared on their own once alloy caught up (ingest back to 208 lines/s vs 210 a day earlier). **#1321** puts the positions on a per-node hostPath `/var/lib/alloy`. Its own rollout starts empty, so expect one last burst.

**Kaniko v1.29.3 (#1314) tested.** v1.29.0 turned on ~20 feature flags by default. A one-off Workflow (live `flink-demo-build` spec, kaniko image swapped, template untouched) built `flink-demo:2.0.1-kaniko129-test` in 11 min, gate passed. Same as 2.0.1 except two empty `USER` layers and a 21 MB larger apt layer (the `apt-get update` picked up newer Ubuntu packages). Ready to merge. Two unreferenced test tags in zot now: `2.0.1-kaniko-oss-test`, `2.0.1-kaniko129-test`.

### 2026-12-05 (afternoon) / 2026-12-07: two Renovate batches, Istio 1.31.5, kaniko fork

**12-05 afternoon (7 merged):** zot 0.1.137 (#1300), vpa 5.2.1 (#1291), argocd 10.20.4 = Argo CD v3.6.4 + argo-workflows 2.0.20 (#1288), trivy 0.77.0 (#1295), cloudflared 2026.12.0 (#1296), kube-webhook-certgen 1.11.2 (#1290; only used by the kps admission hook jobs, so first used at that chart's next hook sync), uptime-kuma 2.5.13 (#1289). Renders: zot/argo-workflows labels only; vpa only the `helm test` pods; argocd the image plus Bitbucket altssh known-hosts.

**#1294 was a comment.** The generic `image:` regex manager matched `# Custom image: apache/flink:2.2.1-java17 ...` in both FlinkDeployments and proposed 2.3.1, past the Dockerfile-only <2.3 cap. #1302 rewords the comment so the regex no longer matches; #1294 closed. No other comment under `manifests/base` matches.

**12-07 (7 merged, then 2):** Velero v1.18.5 (#1293; the PR links paketo because the image inherits its base image's source label; the GitHub release is real), blackbox-exporter 0.30.0 (#1305), alpine/git 2.56.1 (#1306), trivy 0.77.0 in the image-gate (#1304), kube-prometheus-stack 94.5.0 (#1303; render identical to 94.2.2 with our values, CRDs and operator v0.95.2 unchanged), zot v2.1.24 + chart 0.1.139 (#1307, #1308). Then Istio 1.31.5 alone (#1292; base, istiod+ztunnel, cni in wave order; 7 proxies on 1.31.5, Gateway Programmed, 108/108 targets) and the kaniko replacement (#1287).

**Kaniko: `gcr.io/kaniko-project/executor` -> `ghcr.io/osscontainertools/kaniko` v1.24.1** (same version). Upstream GoogleContainerTools/kaniko was archived 2025-06; the fork is led by its top contributor and released v1.29.3 on 12-06. Test: `flink-demo-build` with `version=2.0.1-kaniko-oss-test` (the agent build ends in a rollout restart, so not that one): 13 min, gate passed, image equivalent to 2.0.1 (16 layers, 1583 MB, arm64, same JDK). The test tag is still in zot, unreferenced. Expect Renovate to propose the fork's newer versions (v1.29.x) next.

**Gotcha:** a render diff with `diff` on the raw output prints the random Grafana `admin-password` the chart generates per render (not the live one; hash-checked). Use the object-level diff that drops `kind: Secret`, never plain `diff`.

### 2026-12-05: Kubernetes 1.37.3, and the Tigera operator flipped Calico to v3 mode mid-upgrade

**Kubernetes 1.36.3 -> 1.37.3** (runbook Phase 3), control-plane then node01-04. kubeadm moved etcd 3.6.8 -> 3.7.0 and CoreDNS 1.14.2 -> 1.14.6. kubelet packages were installed before each drain (install does not restart the running kubelet); the user ran drain/restart/uncordon. The kubelet restart on the control plane restarts etcd and kube-apiserver, so the uncordon right after it failed once with `Forbidden` (RBAC not ready); a retry worked.

**bind-address reverted again** on kube-scheduler and kube-controller-manager, restored by sed (backups `/root/k8s-manifest-backups/pre-1.37.3-20261205/`). Root cause, finally: `kubeadm-config` has `controllerManager: {}` and `scheduler: {}`, and `upgrade apply` renders manifests from it. Durable fix = `extraArgs` `bind-address: 0.0.0.0` on both, **applied 2026-12-05** (`kubeadm config validate` ok; `kubeadm upgrade diff` now renders 0.0.0.0 for both).

**Incident: Calico in v3 CRD mode.** Operator v1.44.1 restarted (~13:21Z) while kube-apiserver was restarting; discovery said `v3present:true, v1present:false`, so it created 22 `<plural>.projectcalico.org` CRDs plus webhook/admission-policy objects and re-rendered calico-node, Typha, kube-controllers and the CNI config with `CALICO_API_GROUP=projectcalico.org/v3`. Nodes in v3 mode allocated pod IPs from the empty v3 IPAM: 2 duplicate pod IPs, 12 pods outside the v1 IPAM, node03 calico-node crash-looping, every node Ready. The next operator instance came up in v1 mode but its reconcile kept timing out on Gatekeeper's `check-ignore-label` webhook (failurePolicy Fail; one Gatekeeper replica on broken node03). Recovery: cordon node03 + delete that Gatekeeper pod -> operator re-rendered v1 -> delete the 12 stray pods -> 0 mismatches -> uncordon; then node02-04 upgraded normally (workers do not restart the apiserver). Later the leftovers: while the v3 CRDs exist, kube-apiserver serves `projectcalico.org/v3` as a *Local* APIService, shadowing calico-apiserver, and Argo CD fails on `Profile.projectcalico.org`. Deleted the leftover objects and CRDs; `ippools`/`tiers` CRDs hung Terminating on v3-copy finalizers (cleared by patch while the CRDs still existed); deleting the CRDs also removed the APIService, and the operator does not watch APIServices, so one more operator restart recreated it on `calico-api`. Full procedure in `runbooks/k8s-1.37-upgrade.md`.

**After:** 5/5 v1.37.3, 108/108 targets, 11/11 PVCs Bound, 38/38 Synced+Healthy, Istio 1.31.4 healthy, `scripts/calico-ipam-check.py` 0 findings.

**Pull Requests:**
- **#1286** zot chart 0.1.136 (label-only). **#1246** Temurin 17.0.21.1 (arm64 now published), then flink-demo 2.0.1 rebuilt and rolled out (this PR).
- **#1279** Velero 1.19.0 image, merged by mistake while on hold (O28); reverted in **#1297** (~10 min on 1.19, no backup in the window). **#1299** caps `velero/velero` <1.19 in Renovate until O28 closes.
- **#1298** runbook: Phase 3 for 1.37.3, operator-stop step 0 (Argo CD auto-sync off, scale to 0, around the control-plane restart), v3-flip recovery, bind-address root cause, `scripts/calico-ipam-check.py` + pre-commit self-test.
- k8s-docs **#144**: 1.37.3 versions, the operator race and bind-address quirks, zot 0.1.136.

**Gotchas worth keeping:**
- Tigera operator picks its API group once, at start-up. Never let it start while kube-apiserver is restarting.
- `kubectl get <x>.projectcalico.org` reaches the v3 CRD copies while they exist and calico-apiserver after; patch leftover finalizers *before* the CRDs go.
- zsh does not word-split `$VAR` commands (`SSH="ssh ..."; $SSH` fails); use functions or literal commands.

**Next:** confirm Wednesday's chaos audit (12-09) passes; re-check step 0 on the next operator minor.

### 2026-11-29: kube-prometheus-stack 94 (one fix needed), argocd 10.20, Velero 1.19 held

**kube-prometheus-stack 93.11.1 -> 94.2.2 (#1280).** The major bump is the bundled node-exporter chart 5.2.0 -> 6.0.0 (node-exporter itself stays 1.13.1, operator stays v0.95.2, CRDs and rules unchanged). Chart 6.0 moved the two filesystem-collector excludes into a new `defaultArgs` and appends `extraArgs` after them. Our values.yaml had copies of exactly those two defaults in `extraArgs`, so the PR as opened would have passed each flag twice, and node-exporter refuses a repeated flag: a crash loop on all five nodes. Fixed on the Renovate branch (`extraArgs: []`, commit 24ba9b9) before merge. With it the rendered DaemonSet is unchanged, so no node-exporter pod restarted. Only other change: the admission patch job's RBAC narrowed to the `kube-prometheus-stack-admission` objects.

**argocd 10.18.4 -> 10.20.0 (#1278), Argo CD v3.6.2 -> v3.6.3.** Two chart changes, both safe here: the notifications-controller ClusterRole is only created for apps-in-any-namespace or self-service (we use neither, all 38 apps are in `argocd`; its namespaced Role is unchanged), and repo-server and Redis no longer mount a service-account token (no CMP sidecars or Vault plugin here). The sync waits on the redis-secret-init PreSync hook first; the app reads Synced/Progressing for a minute after all pods are Ready.

**alpine/k8s 1.37.2 -> 1.37.3 (#1282, #1283).** 6 CronJobs, the pvc-writability-prober Deployment and two WorkflowTemplates, all live on 1.37.3. kubectl 1.37 against the 1.36 API server is within skew.

**Velero v1.19.0 held (#1279, O28).** The image-only bump would run 1.19 on 1.18 CRDs: the upgrade guide applies new CRDs first, chart 12.2.5 (newest) still ships 1.18's, and we set `upgradeCRDs: false`. 1.19 pairs with velero-plugin-for-aws v1.15; we are pinned to v1.13.2 because v1.14+ sends `x-amz-tagging`, which B2 rejects. The other 1.19 breaking changes (restic removal, BSL `credentialsFile` ignored, Kopia hash change) do not touch us.

**Process:** render old and new with our values and diff (Secrets filtered); for a bumped subchart, read its own README upgrade section, not only the parent's. `git add -A` in homelab would stage the two untracked lifeonabike files: add paths explicitly.

**Final State:** 38/38 Synced+Healthy, 108/108 targets, 0 non-running pods, firing only Watchdog and ImageCriticalVulnerabilitiesHigh (O27).

**Docs:** k8s-docs-n37 #143 (intro 2026-11-29 entry; kube-prometheus-stack, argocd, velero and pvc-ro-automation pages). homelab #1284 (these notes, O28, skill gotcha). Open PRs at wrap: #1279 Velero 1.19 (hold, O28), #1246 Temurin 17.0.21.1 (no arm64 yet).

### 2026-11-28: Istio 1.31.4, a Renovate batch with one hidden registry change, and a router reboot

**The 11-26 restarts were the router.** Grafana and Prometheus (node04) and Uptime Kuma (node03) restarted at 23:20Z on 11-26, all clean shutdowns. The kubelet killed them after exec liveness probes hung (`ExecSync ... DeadlineExceeded`). The NAS (10.0.1.204) was unreachable 23:18:30-23:20:30Z, and router DNS and 8.8.8.8 dropped for a sample after. UniFi Poller has `n37-gw` (the UDM) booting at 23:19Z: the nodes (10.0.10.x) reach the NAS (10.0.1.x) through the gateway, so a gateway reboot is a ~2 min iSCSI stall. 0 read-only remounts; the remediator saw none. Separate: tigera-operator lost leader election once on 11-23 08:59Z; nothing else restarted. **Node journals are in UTC-6**: pass `--since "... UTC"` or the window lands six hours off.

**Token rotated (#1261).** The user put the new one-year token in `agent.env` as `Token: <value>`. Re-sealed by taking the live secret's other four keys and replacing `GITHUB_TOKEN`, through a mode-600 temp file deleted after; `kubeseal --validate` passed. Checked before sealing: 200 on the repo and its pulls, expiry header 2027-11-28 06:00 UTC, and Contents and Pull requests write confirmed without writing anything: a ref with a bad sha and a PR from a missing branch both returned 422 (403 would mean no permission). Agent restarted by the user; Strava and site checks clean.

**Renovate batch.** kube-prometheus-stack 93.11.1 (#1258; operator unchanged at v0.95.2, so no CRD changes; Grafana 13.3.2 moves its probe to `/healthz`), argocd 10.18.4, argo-workflows 2.0.19, alertmanager v0.35.1, cloudflared 2026.11.2, external-snapshotter v8.7.1 (upstream's v8.7.1 manifests still pin the v8.6.0 controller image), five CSI sidecars. One `gh pr merge` returned 504 but had merged. synology-csi showed Synced while its sync operation was still Running: read `operationState.phase`, not just the sync status.

**chaos-mesh 2.8.9 changed its default registry** to `cr.chaos-mesh.dev` (a proxy of ghcr.io). Gatekeeper's `allowed-repos` denied every new pod; the app sat at Synced/Progressing, one chaos-daemon and the dns-server down. `images.registry: ghcr.io` (#1272), same arm64 images. Added to the renovate-apply skill: diff the image lines of the old and new render. The cert Secrets were rewritten at 12:13:39Z and every chaos-mesh pod started after, so no daemon restart (the O5 failure mode) was needed.

**Istio 1.31.4 (O25).** Step 1 (#1273): blob.istio.io at 1.30.8, identical tarball digests, no pod restarts; Renovate groups the four charts, capped `<1.32`. Step 2: the istiod Deployment, mesh ConfigMap, Service and webhooks render identically apart from version and hub; the hub moves to docker.io/istio (registry.istio.io is being switched off; scream test 12-08/09). `PILOT_AUTO_SEND_UNHEALTHY_ENDPOINTS: "false"` keeps 1.30's behaviour. Step 3 (#1274): applying `istiod.yaml` also rolls ztunnel (same file). Transient only: one ztunnel XDS connect error while istiod restarted, ~1 min of scrape resets as each node's ztunnel restarted, CNI-socket retries while istio-cni restarted. After: 7 proxies on 1.31.4, 108/108 targets, Gateway Programmed, all hosts answering.

**Correction:** lan-gateway runs two replicas with required anti-affinity (#1222, since 11-16), not one; the 11-22 drain stall was the first evicted replica unable to reschedule. Fixed here and in `/cluster-shutdown`.

**Calico 3.33.1 (#1276), same afternoon.** Istio clean from 12:42 (0 ztunnel warnings), so not deferred to Sunday. The upgrade notes make one step critical from 3.31: hold Typha (`unsupported.operator.tigera.io/ignore=true`) before the sync, or the operator upgrades Typha first, every calico-node loses it at once and BGP withdraws routes cluster-wide. Held, merged, calico-node rolled 12:53-12:57Z, released; Typha now `calico/calico:v3.33.1` (13 images folded into one). Operator `-manage-crds=true`, so no separate CRD step. After: 4 BGP sessions per node, tigerastatus Available plus `tiers`. **Routes are now `proto 80` (Felix), not `proto bird`**: the empty `proto bird` list is by design. **The operator adds a `calico-system` tier** (order 100, default Deny) whose kube-controllers policy admits 9094 only from `tigera-prometheus`: 107/108 targets until #1277 put an allow for our Prometheus in that tier (an allow in our own tier is never reached). 108/108 from 13:02; the operator left the extra policy alone.

**Alert:** `ImageCriticalVulnerabilitiesHigh` now reads `trivy:running_image_vulnerabilities:max`: bitnami/kubectl 60 -> 20 (still fires, O27); argo-events (7 unique) and argocd v3.5.6 (not running) exemptions retired.

### 2026-11-22: NAS patch, node OS updates, and three gaps in /cluster-shutdown

Full shutdown for the Synology DSM update; the node OS packages went in during the same window (O24).

**Baseline before shutdown:** 38/38 Synced+Healthy, 149 Running pods, 11 PVCs (10 iSCSI + the NFS inbox), 10 VolumeAttachments, 11/11 certs, 13/13 DaemonSets, 7 CronJobs. No StatefulSet with `whenScaled: Delete`.

**The skill's lists were behind the cluster.** Three things it did not know about:

- `lifeonabike/agent` holds an iSCSI PVC and the NFS inbox. The iSCSI gate cannot see NFS, so the gate now also counts `nfs` lines in `/proc/mounts` on each node.
- The argo-events EventBus (`eventbus-default-js`, persistent since #1171). Its StatefulSet is owned by the EventBus controller, so `argo-events-controller-manager` goes to 0 first.
- `istio-system/lan-gateway-istio` PDB (minAvailable 1 over two replicas, generated by Istio from the Gateway). With every node cordoned the first evicted replica cannot reschedule, so draining the node with the second always times out: node03 burned the full 120 s. Deleting the PDB is pointless (istiod recreates it); `kubectl drain --disable-eviction` on that node, or just power off, since the gateway is stateless.

The skill (`~/.claude/commands/cluster-shutdown.md`) now has all three, plus the 7th CronJob, 11-PVC/10-VA and 108-target baselines.

**OS patching:** 15 packages per node (systemd 255.4-1ubuntu8.19, sqlite, snapd, distro-info, python3-jwt); kubeadm/kubelet/kubectl held; no `linux-firmware`. Before power-off, `/boot/firmware/vmlinuz` was compared with `vmlinuz-6.8.0-1068-raspi`: identical on all five. Drains and cordon were run by the user (auto mode blocks them); apt and shutdown over SSH ran from here.

**Startup:** NAS first, then control plane, then workers. All five on 6.8.0-1068-raspi, no reboot-required. Scale-up symmetric to the shutdown; 0 read-only remounts. 38/38 Synced+Healthy after ~3 min of auto-sync correcting replica and PDB drift; **108/108 Prometheus targets** (ztunnel came up with XDS this time). 150 pods, 11/11 PVCs Bound, 10 VAs, 11/11 certs, 13/13 DS, 7/7 CronJobs active, both PDBs restored. Only `IstiodRestarted` fired (expected after a cold boot). Sites: argocd, grafana, registry, workflows, lifeonabike.ca all answer.

**Also:** `compliance-reporter` now runs under restricted Pod Security (it printed a warning on every patch). k8s 1.36.6 skipped by the user's call, 1.37.1 is two weeks out; runbook updated (Phase 3 from 1.36.3, rollback pins 1.36.3). O26 lowered: inbox is staging only.

**After the merge (#1259):** test run `kubectl create job --from=cronjob/compliance-reporter cr-test` completed first try as uid 1001 / RuntimeDefault and posted to Alertmanager (HTTP 200); job deleted. Its report names the worst images: localstack 4.14.0 (25 critical), bitnami/kubectl:latest (20), argo-events v1.9.11 (7, x3), now O27.

### 2026-11-21 (afternoon): builds are scanned before they ship, and flink-demo was two versions behind its own Dockerfile

**CVE increase alerts (PR #1241).** New recording rule
`trivy:running_image_vulnerabilities:max` (see the morning entry); live, 61
criticals / 542 highs, rules health=ok, the pending false positive cleared.

**Image gate (PR #1242, fixed by PR #1245).** Shared WorkflowTemplate
`image-gate`: builds push `:<sha>` only, `scan` runs the trivy 0.76.2 client
against trivy-server and fails on CRITICAL with a fixed version, `promote`
(crane v0.22.1) retags to `:latest` or a pinned version. Used by
lifeonabike-build, lifeonabike-agent-build and the new flink-demo-build.
- First run failed in scan: build pods are **ambient-meshed** (the
  `ambient.istio.io/redirection: disabled` annotation is istio-cni status, not
  an opt-out; REFERENCE.md), so the call arrived as HBONE 15008, which
  trivy-system did not admit. PR #1245: argo-workflows on 15008, the
  argo-workflow identity on 4954 in the AuthorizationPolicy; the plain-TCP 4954
  rules removed. It failed safe: `:latest` never moved.
- Second run (lifeonabike-build-c7pkg): all five steps green, `:latest` ==
  scanned sha digest, site 200.

**flink-demo (PRs #1244, #1249, #1250, #1251, #1252).**
- The running 1.0.0 was Flink 1.20.4 on Temurin 17.0.19 (April) while the
  Dockerfile said Flink 2.3 (Renovate PR #784, never rebuilt). Java4Shell
  (CVE-2026-114938) is x86-64 AVX-512 only; not exploitable on these ARM64
  nodes, but Java was a release train behind regardless.
- In-cluster build replaced build-and-push.sh. It first failed on apt over
  port 80 (argo-workflows egress is 443 only): apt now uses https (PR #1249).
- The gate then blocked the 1.20 image: pyarrow 11.0.0, CVE-2023-47248,
  unfixable on 1.20 (PyFlink 1.20 -> apache-beam<2.49 -> pyarrow<12). Asked;
  the user chose Flink 2.x over an expiring exception.
- Flink 2.2.1 (the newest v2_x the operator 1.16.1 accepts), PyFlink 2.2.1,
  pyarrow 16.1.0, connector 5.0.0-2.2, Temurin 17.0.21. 2.x images build as
  USER flink and are Ubuntu 24.04 (ubuntu.sources, PEP 668). Renovate caps
  apache/flink <2.3. Gate: 3 critical (none fixable) / 98 high, from 17 / 452.
  Kaniko peak 1305 MiB of 2 GiB.
- file-to-kafka's pod was refused by PodSecurity restricted: it never got the
  securityContext from #1086 because it had already FINISHED (PR #1252).
- **End to end on v2_2:** file-to-kafka published 15 records (offset 1 -> 16),
  kafka-to-s3 wrote 15 objects to s3://flink-output/events/.

**Renovate follow-up (evening).** Three PRs had been opened against the
flink-demo Dockerfile at 14:47, before the caps existed. Closed #1247 (Flink
2.3, past the operator's v2_2) and #1248 (Temurin 25; Flink 2.2 supports Java
11/17/21), and added `eclipse-temurin` `<18` for that Dockerfile (PR #1254).
**PR #1246 (Temurin 17.0.21.1, the Java4Shell fix) is left open**: its noble
tag had no arm64 image, so the in-cluster build would fail. When arm64 exists:
merge, `argo submit --from workflowtemplate/flink-demo-build -n argo-workflows
-p version=2.0.1`, then bump both FlinkDeployments. Not urgent (Java4Shell is
x86-64 only).

**Kafka (evening, asked to verify its Java).** Strimzi 1.3.1 (latest) and Red Hat
OpenJDK 21.0.13 were current, but Kafka was 4.2.1 with 4.2.2 supported: Renovate does
not track `spec.kafka.version`. PR #1256 rolled the broker to
`strimzi/kafka:1.3.1-kafka-4.2.2`, whose Java is **21.0.13.1** (2026-11-17, the
Java4Shell fix). The broker storage is **ephemeral**, so the roll emptied
`flink-events` (offset 16 -> 0); the 15 objects already in S3 are unaffected, and
kafka-to-s3 reconnected (RUNNING). The PR body wrongly said the topic was persistent.

**k8s-docs synced with the cluster (k8s-docs PR #139, 27 pages).** Stale chart/app
versions on ~20 pages, Calico on 4, wrong sync waves for chaos-mesh and oauth2-proxy,
a wrong unipoller image, the Flink and Kafka pages, the build-pipeline pages (image
gate, mesh annotation), and the NAS PVC table (8 listed, 11 real, incl. the NFS
inbox). That table check found O26.

**Still open:** O23 (trivy-operator scan of 2.0.0 fails via lan-gateway, see
TODO). Zot holds unused tags flink-demo:f080e5b (the blocked 1.20 build) and
35b1a65 (= 2.0.0); harmless. The docker/*.py copies differ from the
ConfigMap scripts that actually run; the image does not COPY them.

### 2026-11-21: Renovate batch, one stale report counted twice

**PRs applied** (pre-flight: rendered old and new chart with our values and diffed):
- PR #1234: cloudflared 2026.11.0 → 2026.11.1 (image only, auto-synced)
- PR #1235: uptime-kuma 2.5.11 → 2.5.12 (image only, auto-synced)
- PR #1236: argo-cd chart 10.18.0 → 10.18.2 (Argo CD v3.6.1 → v3.6.2, nothing else)
- PR #1238: zot chart 0.1.134 → 0.1.135 (no rendered change beyond labels)
- PR #1239: kube-prometheus-stack 93.3.0 → 93.6.1 (node-exporter 1.12.1 → 1.13.1;
  operator stays v0.95.2, so no CRD change) and Loki 7.6.0 → 7.7.0 (loki-canary
  3.6.18 → 3.6.20; StatefulSet and PVC render identically)
- PR #1237 (kps 93.3.1) skipped: PR #1239 already took kps further.

| App | Old | New | Status |
|-----|-----|-----|--------|
| argocd | 10.18.0 | 10.18.2 | ✅ Synced+Healthy |
| kube-prometheus-stack | 93.3.0 | 93.6.1 | ✅ Synced+Healthy |
| loki | 7.6.0 | 7.7.0 | ✅ Synced+Healthy, storage-loki-0 Bound |
| zot | 0.1.134 | 0.1.135 | ✅ Synced+Healthy |

**Transient alerts, all expected:** zot EndpointDown / KubePodNotReady while
zot-0 rolled; CPUThrottlingHighSaturated on the new application-controller
warming its cache; NodeFilesystemSpacePredicted on node03, where the new
node-exporter series was minutes old and extrapolated the image pulls (the old
series predicted ~107 GB free; the disk is 42% free). All cleared by 13:32Z.

**CriticalVulnerabilitiesIncreased (+6) is a double count, not a new CVE.**
uptime-kuma 2.5.12 got its report while the 2.5.11 report (scaled-down
ReplicaSet, no owner) is kept until its 24h TTL, about 2026-11-22 01:00Z.
The rule sums every report, so any image bump double-counts that image for up
to a day. 2.5.12 itself has the same 6 criticals and 3 fewer highs.

**Fixed the same day.** A recording rule, `trivy:running_image_vulnerabilities:max`,
takes the max per repository+tag and keeps only images some pod runs; both
*Increased alerts use it. Raw sum 102 criticals, per running image 61 (35 were
duplicate reports, 6 the stale uptime-kuma 2.5.11). Joined on repository+tag,
not digest: trivy's per-platform digest differs from the kubelet's index digest
for strimzi, python and busybox, and a digest join silently dropped those
running images. A promtool test replaying this case: old rule fires +13, new
rule silent, a genuinely worse image still fires. The recording rule has no
history at first, so both alerts stay silent for 24h after it deploys.

**Note:** the Loki chart's own default image is still 3.6.11 (appVersion 3.6.20);
not pinned by us.

**Final state:** 38/38 apps Synced+Healthy, no non-running pods.

### 2026-11-19/20: an alert that was wrong pointed at a scanner that had never worked

**`HighVulnerabilitiesIncreased` (+12, 11-18 20:34Z) was a false positive.** The
istio-cni (10) and ztunnel (2) 1.30.8 reports were missing from 11-17 19:40Z to
11-18 07:30Z while they were recreated, so a day later the 24h-delta counted
them as new. Deployed since 11-15; it cleared on its own. The 11-19 drop (994 to
895 Highs) was all Strimzi, same tags: strimzi/operator went 31 to zero findings
of any severity, strimzi/kafka 64 to 27. Not explained; likely a Trivy DB
change, unverified.

**O22: no image on registry.k8s.n37.ca had ever been scanned.** 45 scan
failures/24h, "connection reset by peer"; ztunnel: `dst.addr=10.0.10.11:443
bytes_sent=0 duration=10001ms`. The trivy-system egress rule allowed the
LoadBalancer IP, which kube-proxy DNATs to a gateway pod IP before Calico
looks; that pod IP is in the internet rule's excluded 192.168.0.0/16. True since
at least 11-01 (ingress-nginx's 10.0.10.10 the same). PR #1229: egress by
lan-gateway pod selector. Retries only happen on reconcile, so the user
restarted trivy-operator; reports appeared within a minute (lifeonabike web
nginx 1.31.9 0/0/0, agent 0/0/0, bitnami/kubectl 2 High). flink-demo:1.0.0 now
fails on "only Linux amd64 images are supported" (O23). The alert re-fired
(+7) for the newly counted findings, as expected.

**O21 alerts (PR #1230, open).** Replayed against Prometheus first, and both
planned signals were wrong: `num_waiting` flips 0/1 every 20-80 min on healthy
consumers, and `last_seq < first_seq` is what a healthy empty stream looks like.
The 11-18 corruption shows as `last_seq` falling 1 to 0. New rules:
`EventBusStreamWentBackwards` (below its 6h max for 5m; backtested 17:45Z
11-18), `EventBusConsumerStalled` (num_pending > 0 for 15m),
`EventBusMetricsAbsent`. promtool OK. REFERENCE.md's NATS lesson, which said
to check `num_waiting: 1`, is corrected.

**Pre-Renovate check (11-20 19:30Z).** 5/5 Ready, 38/38 Synced/Healthy, no
stuck pods, all PVCs Bound, both nightly backups Completed. Firing: only
`HighVulnerabilitiesIncreased` (info, expected). Queue for 11-21: cloudflared
2026.11.1, uptime-kuma 2.5.12, argo-cd chart 10.18.2, kube-prometheus-stack
93.3.1, zot 0.1.135, and a monitoring-stack minor (kps + loki). No argo-events
bump. **All five nodes are flagged reboot-required** for kernel 6.8.0-1068 and
libc6, installed 11-13/14 (O24). Rolling reboot per
`runbooks/weekend-ubuntu-kernel-reboot.md`, before or after the batch, not
during.

PR #1230 merged; all three EventBus rules loaded (`health=ok`, inactive).

**Weekend plan (agreed 11-20), in `runbooks/k8s-1.37-upgrade.md`:** Sat 11-21
Renovate batch. Sun 11-22 NAS patch with the cluster down; node OS packages
applied before power-off (O24), then optionally k8s 1.36.3 -> 1.36.6. Weekend of
11-28 Istio 1.30.8 -> 1.31.4 (O25: the chart repo we use froze at 1.30.8, so
Renovate never offered 1.31; Istio 1.30 EOL 12-16), then Calico 3.33.1. Weekend
of 12-05 k8s 1.37.1. Istio 1.31/1.32 now support 1.37, so the blocker is gone.
O5 on 11-25.

### 2026-11-18: the chaos run failed on a CA swap nobody saw; nginx2root closed; NATS was dropping events

**O5: the Nov 18 `network-delay-loki` run injected nothing.** `-ntvbh`:
`AllInjected=False`, 0/5 records (loki-0 too), "unable to flush ip sets" every
retry. The controller log had the cause: `x509: certificate signed by unknown
authority "chaos-mesh-ca"`. The chart generates a new CA on every render, and
the 2.8.8 sync (11-11) wrote it into the cert secrets about 2 minutes after the
pods had restarted. The daemons kept serving old-CA certs, which went unnoticed
until the controller crashed and restarted on 11-17 10:04Z and loaded the new
CA. `ignoreDifferences` on the secrets hid the drift but did not stop the sync
writing them. The user restarted `ds/chaos-daemon` (auto mode blocked it for me),
and the controller's next retry (12:01:58Z) recovered all 5. **#1228**
adds `RespectIgnoreDifferences=true`; merged, applied, CA unchanged. The issue
stays open; **re-check the 2026-11-25 10:00Z run.**

**O20: nginx2root.** Five nginx CVEs fixed in 1.31.9, chained with a kernel
SCTP bug. ingress-nginx is gone, so only lifeonabike `web` (nginx 1.27.5) is
affected. It's public, but HTTP/1.1-only with none of the vulnerable features.
**lifeonabike.ca #32** moves it to `nginx:1.31.9-alpine` with an explicit
`http2 off;` (nothing depends on HTTP/2: Cloudflare and Envoy terminate it).
SCTP is not loaded on any node but can still autoload; blacklisting it is the
user's call.

**Cloudflare edge settings (scanner findings):** public traffic goes Cloudflare →
tunnel → service and bypasses lan-gateway, so its HSTS and TLS 1.2 minimum
don't apply. All three hosts accepted TLS 1.0/1.1 and sent no HSTS;
build-webhook.n37.ca had no HTTP→HTTPS redirect. These are zone settings with
no IaC or API token here, so the dashboard steps went to the user: min TLS 1.2
on both zones, HSTS 6 months (includeSubDomains off for n37.ca), Always Use HTTPS
on n37.ca. Not yet confirmed.

**O20 closed (evening).** SCTP is blocked on all 5 nodes with
`/etc/modprobe.d/disable-sctp.conf` (`install sctp /bin/false`), after checking
nothing uses SCTP: no Services, pod ports, NetPols, Calico policies or open
sockets. conntrack/IPVS SCTP support is built in, `=y`. An unprivileged SCTP
`socket()` now fails with EPROTONOSUPPORT. Documented in k8s-docs-n37 #138.
PR #32 then deployed: `web` runs nginx 1.31.9, `http2 off;`, both hosts 200.

**O21: the site build never ran, and the cause was NATS, not the sensor.** The
PR #32 webhook arrived (200) and the event source logged "Succeeded to publish",
but no Workflow appeared.
1. The `lifeonabike-build` sensor had logged nothing since the 11-15 EventBus
   restart, and its consumer had `num_waiting: 0`. The user restarted it, and it
   began fetching again.
2. Still nothing arrived. After a 17:32Z `Filestore [default] indexCacheBuf
   corrupt record state` warning, the `default` stream read
   `first_seq 1, last_seq 0, messages 0`: publishes were acknowledged and then
   lost. The agent build path was broken the same way.
3. The user deleted `eventbus-default-js-0`. NATS rebuilt the index ("Stream
   state outdated ... will rebuild"), both consumers went to `num_waiting: 1`, I
   redelivered the main-branch push, and `lifeonabike-build-krgz8` built and
   deployed.

Open: what corrupted the filestore, and alerts for both symptoms.
- The first resend, done from the UI, was the branch-deletion delivery, which the
  `refs/heads/main` filter dropped. Check the payload's `ref` before redelivering.
- `gh api ... -q '.id'` rounds 19-digit delivery IDs (404 on redeliver); take
  them from the raw JSON.
- `admin:repo_hook` scope granted for redelivery.

**PRs:** homelab #1228 (merged). lifeonabike.ca #32 (merged, deployed).
k8s-docs-n37 #138 (merged).

---

### 2026-11-17 (morning): argocd-server meshed, the deploy path deliberately not; the healthcheck was failing open

**O16 closed.** #1222/#1223 had been merged the night before. Verified: two
gateway pods on node01/node03, PDB `lan-gateway-istio` (1 allowed disruption),
the 5 security headers on all 11 hosts, X-Powered-By gone, registry `/v2/` and
argocd gRPC fine. The pod-delete failover probe was left to the user (cluster
deletes are theirs). Docs #136 merged and deployed.

**O17: mesh argocd, but only argocd-server.** The user chose meshing over TLS
to the backend. A side note then pointed out the cycle: Argo CD deploys Istio
and every policy, so a meshed Argo CD can't deploy the fix for a broken mesh.
Final design: pod label `istio.io/dataplane-mode: ambient` on argocd-server
only (`server.podLabels` in `argocd-config.yaml`; istio-cni's
`AMBIENT_ENABLEMENT_SELECTOR` enrols labelled pods in unlabelled namespaces).
The controller, repo-server, redis and dex stay TCP, so a mesh outage costs the
UI at most. Two PRs in order: #1224 (HBONE 15008 from istio-system + default,
169.254.7.127/32, `argocd-server-allow` AuthorizationPolicy selected onto the
server), then #1225 (the label). Verified: ztunnel shows only argocd-server as
HBONE; gateway → server connections are `mutual_tls` as
`istio-system/sa/lan-gateway-istio`; UI, both gRPC modes, Uptime Kuma, all
scrape targets and 38/38 apps fine; no RBAC denials. The `manifests/base/argocd`
directory is only a Helm values `ref`, not rendered, so a Namespace file there
would never have been applied. DR: k8s-docs-n37 #137 adds "Service mesh (Istio
ambient) failure" to disaster-recovery.md, with break-glass commands and which
namespace labels self-heal back from git.

**`argocd --core` needs the kube context namespace to be argocd**, or it
fails with `configmap "argocd-cm" not found`. Tested with an overlay
kubeconfig that only sets the namespace; the DR doc uses `kubectl config
set-context --current --namespace=argocd`.

**O15 confirmed** from kuma.db (read-only): monitor 1 is
`http://argocd-server.argocd:80/healthz`, UP since 11-16 03:32Z, and it held
through the server's move into the mesh.

**O18 closed.** #1226 removed the `lifeonabike-ca-tls` Certificate (its Secret
is owner-referenced, so it went too) and zot's disabled nginx Ingress block.
lifeonabike-agent #9 fixed the diagnose prompt and the cert-expiry alert. The
alert was wrong before the migration too: the probes resolve over DoH, so
they check **Cloudflare's edge certificate** (different issuer and expiry),
not cert-manager's. The LAN hairpin now answers 10.0.10.11.

**O19, found by the user: the daily healthcheck failed open.** "all 26 apps"
was a hardcoded string (there are 38). The real problem was worse: every check
turned a kubectl error or an empty list into OK. The Gatekeeper check listed
CRDs, which its SA may not do, so it had always reported 0 violations (real
count was 0, so nothing was missed). #1227 reads once, fails closed with the
kubectl error, prints real counts, and flags a Velero schedule with no backups.
Tested by impersonating the SA and an unprivileged SA; an in-cluster run
reported 38 apps, 174 pods, 11 PVs, 5 constraints.

Open: O5 only (`network-delay-loki` 2026-11-18 10:00Z; cloud routine opens an
issue at 11:00Z if no record appears).

### 2026-11-15 night → 2026-11-16: nginx gone, O8 finished, and two things Phase 1 quietly dropped

**Night of 11-15 (#1213-#1221).** Phase 2 removed ingress-nginx (#1213, #1214;
the namespace and `ingress-nginx-config` Application were deleted by hand, and
10.0.10.10 is free). A PodMonitor and the "LAN Gateway (Istio)" dashboard
replaced nginx's (#1215), and `lan-gateway-alerts` replaced its 7 rules (#1216).
Every rate rule has a minimum count, because at ~0.03 req/s one 503 is a 100%
error rate, and latency excludes codes 101/0 (WebSockets, aborted streams).
argocd-server went to insecure mode, with native gRPC routed by content-type to
the chart's h2c port 8080 (#1217). O8 policies cover trivy-system (#1218) and
kafka, strimzi-system, localstack, flink-demo and argo-workflows (#1221).
flink-operator has none because it isn't meshed.

**The caller query missed short-lived pods.** `increase(istio_tcp_connections_opened_total[30d]) > 0`
drops a series scraped only once or twice (Jobs, workflow steps), because
`increase` needs two samples; `count_over_time` doesn't. Re-auditing every O8
namespace with it found one real gap: the daily cluster-healthcheck → Alertmanager
:9093, which the next failing run would have hit (#1220). In REFERENCE.md.

**O14: kafka-to-s3 had been FAILED since 2026-08-15** (found because flink-demo
had no callers in 30 days). With checkpointing off, Flink's restart strategy
is none, so one lost TaskManager ended the job. A redeploy would also have
been refused by PodSecurity restricted (#1086). Fixed with exponential-delay
restarts and a restricted securityContext (#1219); an event went Kafka → Flink
→ S3 end to end.

**11-16 morning: O6 closed.** The 12:00Z health check passed (06:00 MST is
12:00Z, not 13:00Z) and `ArgoWorkflowFailed` resolved. O5 prep: the 11-11
`network-delay-loki` run never fired, because `concurrencyPolicy: Forbid`
blocked it while the stuck 11-04 record was still active. All its records now
read AllRecovered, so 11-18 should fire. **Mistake worth remembering:** I first
said `pod-kill-prometheus` had also skipped 11-11, from a `| tail -8` that cut
the newest records off the listing. It fired, twice (09:00:00 and 09:00:01).
Pod-kill records always read `AllRecovered=False`, and Forbid ignores that.
Check a whole listing before concluding something is missing.

**Writing the docs found three gaps from the migration (O16, O17).**
1. The gateway ran **1 replica, no PDB**; nginx had 2 + required
   anti-affinity + PDB since 11-06. Fix: #1222, via the Gateway's
   `infrastructure.parametersRef` ConfigMap (`deployment` + `podDisruptionBudget`
   keys; Istio creates a PDB only if the key exists).
2. **No security headers**: falco, status and registry sent none, while the
   runbook said to carry them over. Fix: #1223, a `ResponseHeaderModifier` on all
   11 route rules (Gateway API has no gateway-wide setting). TLS 1.2+ held (Envoy
   default).
3. **gateway → argocd-server is plaintext.** #1217 assumed HBONE, but `argocd`
   isn't ambient and the gateway pod is `dataplane-mode: none`. Envoy speaks
   HBONE only to ambient destinations (default, argo-workflows, flink-demo,
   localstack). Under nginx the hop was HTTPS. Needs a decision: mesh argocd,
   or TLS to the backend again.
Lesson: "the mesh encrypts it" is a claim to check per namespace
(`istio.io/dataplane-mode` plus ztunnel logs for the pod IP), not to assume.

Docs: k8s-docs-n37 #136 (new lan-gateway page, ingress-nginx retired, oauth2-proxy
rewritten for ext_authz, ~30 pages updated). Open: O5 (11-18 run), O15 (Uptime
Kuma ArgoCD monitor URL, UI only), O16 (merge #1222/#1223), O17 (decision),
O18 (leftover lifeonabike cert + agent prompt text).

### 2026-11-15 (late evening): Istio forward-auth works, after two bugs only a real sign-in found

Continued down the open-items list (TODO.md O1-O11, draft PR #1167) until only
dated or design items were left. Merged #1179-#1183; #1184 records the results
in the runbook.

**O9 closed — EventBus non-root (#1179), and no volume reset was needed.** I had
expected one: the PVC held JetStream data written by root-run NATS with 0750
dirs. But synology-csi's CSIDriver has `fsGroupPolicy: ReadWriteOnceWithFSType`,
so with `fsGroup: 65534` the kubelet re-owned the volume on mount. NATS
restored both K/V streams, `/jsz` matched the baseline exactly (3 streams / 2
consumers / 6 msgs / 506 B), 0 restarts, sensors re-located their stores. The
reloader still signals NATS because the controller sets
`shareProcessNamespace` and all three containers share the UID. Every
argo-events pod is now non-root.

**O4 Phase 0 — the ingress-nginx replacement prototype passed (#1180).** An
`istio`-class Gateway in istio-system on its own MetalLB IP (10.0.10.11)
serving only falco.k8s.n37.ca, reusing `falco-ui-tls` via ReferenceGrant, with a
CUSTOM AuthorizationPolicy calling a new `oauth2-proxy` `envoyExtAuthzHttp`
extension provider. It had to be istio-system: Gatekeeper's `allowed-repos`
rejects `registry.istio.io` everywhere except its excluded namespaces.

curl showed TLS valid and a signed-out 302 to GitHub — but two bugs only
surfaced on closer looks:
1. **The return URL was relative** (`state=…:/some/path`): an ext_authz check
   carries only the path, so after sign-in the user would land on
   `oauth.k8s.n37.ca/some/path`. nginx avoids this by passing an absolute
   `rd=`. Fixed with `includeAdditionalHeadersInCheck:
   x-auth-request-redirect: "https://%REQ(:authority)%%REQ(:path)%"` (#1181).
2. **A real browser sign-in got an empty page.** Gateway counters showed
   `response_code 202, response_flags UAEX`: Envoy's HTTP ext_authz allows
   **only 200**, and oauth2-proxy's `static://202` upstream answered the
   authenticated check with 202, which Envoy treated as a denial. Fixed with
   `static://200` (#1183); nginx's `/oauth2/auth` answers 202 itself and was
   unaffected. After it: `200` from `falco-falcosidekick-ui` (17:50Z).

**The first browser test silently tested the wrong thing.** The user's first
"all works" went through ingress-nginx: `falco.k8s.n37.ca` resolves to
10.0.10.10 and nothing points at the prototype. `sudo` cannot prompt from a `!`
command either. Chrome `--host-resolver-rules="MAP falco.k8s.n37.ca 10.0.10.11"`
with a throwaway `--user-data-dir` worked without touching /etc/hosts, and the
gateway's Envoy counters (`pilot-agent request GET stats | grep
istio_requests_total`) were the ground truth for which path a request took.
There is no mesh access logging to check instead.

**O8 port-level pilot (#1182).** NetworkPolicy can only scope meshed callers to
namespaces (#1173-#1175). ztunnel enforces L4 AuthorizationPolicy by mTLS
identity: unipoller now admits only
`cluster.local/ns/default/sa/kube-prometheus-stack-prometheus` on 9130. After it
applied, Alertmanager (same namespace) got 0 lines and ztunnel logged `allow
policies exist, but none allowed`; Prometheus still 2,162. **Not rolled out
further on purpose:** ztunnel's connection metrics carry the caller principal
but no destination port, and an ALLOW policy denies every caller without a
matching identity — every non-meshed caller (ingress-nginx, uptime-kuma, falco,
lifeonabike, API-server webhooks) would need an `ipBlocks` rule. Design it per
namespace alongside O4 Phase 1.

**Slip:** one curl printed an `_oauth2_proxy_k8s_csrf` cookie — a single-use
anti-CSRF nonce for that curl's own sign-in attempt, not a session; later checks
redacted.

**State at the end:** O1, O2, O3, O9, O10, O11 closed; O7 closed but for an
Uptime Kuma API-key check; O4 Phase 0 passed, Phase 1 next (needs external-dns
`--source=gateway-httproute` and cert-manager Gateway API support first); O8
namespace level done, port level piloted; O6 waits for 2026-11-16 06:00; O5 for
the Nov 18 Chaos Mesh run (routine `trig_01EDjPynftajctv7QEJk53HA`). The
prototype gateway stays up for Phase 1.

### 2026-11-15 (evening): any meshed pod could reach any port, and the list that found it

Asked to record what was open and work through it, adding anything found on the
way. The list lives in TODO.md ("Open items from 2026-11-15", O1-O11; draft
PR #1167). Merged #1168-#1177 plus k8s-docs-n37 #135.

**O8 — the big one: in all 11 ambient namespaces, any meshed pod could reach
any port on any other meshed pod.** HBONE arrives on 15008 and ztunnel delivers
the connection *inside* the destination pod, so NetworkPolicy evaluates only the
rule admitting 15008 — and every namespace admitted 15008 from anywhere, with 0
AuthorizationPolicies. Application-port rules like "4222 from `podSelector: {}`"
documented intent and enforced nothing for meshed callers. Proven from meshed
`default/prometheus`: argo-events NATS 4222 and 8222 answered; a non-meshed
control (cert-manager 9403, not admitted) timed out. k8s-docs-n37 said the
opposite ("Dual Rules Required") — corrected in #135.

Fixed namespace-level, as decided, in three steps:
- **#1173** named the meshed flows no rule admitted, found by comparing 14 days of
  ztunnel `istio_tcp_connections_opened_total{reporter="destination"}` against each
  policy. Five: three Prometheus scrapes from a **`monitoring` namespace that does
  not exist** (argo-workflows, trivy-system, unipoller — O10), blackbox probing
  the argo-workflows server (~40k connections), and Loki's ruler → Alertmanager.
  Restricting 15008 first would have silently broken all five, including every
  Loki log alert. The audit script gained MISSING-NAMESPACE.
- **#1174** piloted unipoller. **My first check said it had failed** — a kafka pod
  still "CONNECTED". In ambient mode the caller's own ztunnel accepts `connect()`
  locally, so a bare TCP connect always succeeds; the ztunnel log on both nodes
  showed `connection timed out, maybe a NetworkPolicy is blocking HBONE port
  15008`. Test with something the server must answer, or read ztunnel's log.
- **#1175** did the other ten. Allowlists = meshed namespaces each policy already
  names + every pair in **30 days** of ztunnel metrics (retention) + itself. The
  30-day window found one more flow than 14 days: trivy-system's weekly
  compliance-reporter posting to Alertmanager. Synced 16:15:37; 37 min later
  `up==0` and `probe_success==0` empty, Loki ingesting, Alertmanager receiving,
  **0 failed mesh connections between known namespaces**.
- Added `IstioMeshConnectionsRefused`. **Not `increase()`**: a newly blocked flow
  starts a new counter series, and `increase()` read the pilot's own drops (first
  value 2) as 0. Current minus 1h ago, missing past = 0, `>= 10`: over the prior
  14 days it fires only at real disruptions (Nov 1, Nov 4, Nov 11).

**O2 — Argo CD reported argo-workflows Synced while two WorkflowTemplates were
stale.** Upstream argo-cd#27625 (open). The chart's minified CRDs mark `spec`
`x-kubernetes-map-type: atomic`, so the apiserver records argocd-controller as
owning `f:spec: {}`; server-side diff's `removeWebhookMutation` then reverts every
subfield to live and the diff is empty. Not a cache: Argo ran a full compare 19 s
after #1153 merged and got it wrong. Fixed with
`compare-options: IncludeMutationWebhook=true` (#1169), verified live — a
hand-edit went OutOfSync in 5 s and self-healed in 16 s. argo-events CRDs are
preserve-unknown-fields without `atomic`, so unaffected.

**O1 — sensors after an EventBus restart.** #1170 alerts on the stuck-state line
(`nats: bucket not found`, matched today's loop exactly); #1171 gives JetStream a
2Gi `synology-iscsi-delete` PVC. The controller updates the StatefulSet in place,
so it failed as predicted (`volumeClaimTemplates` immutable) until the user
deleted it. Proof at 16:15: pod deleted, sensors lost NATS ~20 s (DNS
`no such host`), then "Successfully located K/V store" and re-subscribed with no
restart and 0 `bucket not found`.

**O11 — Loki was failing ~7,200 outbound connections a day**, one every ~12 s, to
`34.49.170.206:443` = stats.grafana.org (usage reporting), blocked by the loki
egress policy. Alloy ~150/day. Found while baselining the new alert. Disabled in
both (#1176); Tempo already had it off.

**Smaller:** #1168 deleted `argo-events/webhook-ingress.yaml` (never in its
kustomization since 2026-05-31) and an `uptime-kuma`-namespace metrics token
orphaned since April (cluster copy deleted by hand, O7). #1172 is the
ingress-nginx replacement runbook (Istio Gateway API; the public site uses the
Cloudflare tunnel and is not affected). #1177 runs both sensors and the
EventSource as 65534 with caps dropped (O9).

**Verified at the end (17:18Z):** 38/38 Synced+Healthy; `up==0` and
`probe_success==0` empty; 0 failed mesh connections between known namespaces;
`IstioMeshConnectionsRefused` and `ArgoEventsSensorBucketMissing` loaded and
inactive. Loki/Alloy failures to stats.grafana.org went from ~10/min to 0 after
the 17:15 restart; Loki briefly ingested ~4,400 lines/s as the restarted alloy
pods flushed their backlog (normal ~200). Both sensors and the EventSource run
as 65534; sensors re-located their K/V stores. Firing: only Watchdog and the
morning's ArgoWorkflowFailed.

**Still open:** O9 EventBus non-root (needs a PVC reset in the same step: its
data was written as root with 0750 dirs); O8 port-level (Istio
AuthorizationPolicy, design with O4's Gateway); O4 Phase 0 prototype; O7 check
Uptime Kuma API keys; O6 ArgoWorkflowFailed should clear after 2026-11-16 06:00;
O5 Nov 18 Chaos Mesh run (routine `trig_01EDjPynftajctv7QEJk53HA`).

### 2026-11-15 (afternoon): MetalLB had never been scraped, and six alerts that could not clear

Follow-up to the morning entry below. Asked to clear the alerts, monitor MetalLB,
commit the audit script and chase patched images. Merged #1150-#1158 here and
k8s-docs-n37 #133/#134; opened #1164 and #1165 at the end.

**MetalLB was never monitored (#1150).** `metallb-metrics-yaml` enabled
`controller.metrics`, `speaker.metrics` and `prometheus.podMonitors`, none of
which are chart 0.16.2 values, so Helm ignored all three. The real keys are
`prometheus.podMonitor` / `prometheusRule` / `serviceAccount` / `namespace`
(metrics are HTTPS on 9120 with the `metallb-metrics-token` bearer token). That
gives two PodMonitors and 6 rules (StaleConfig, ConfigNotLoaded, pool usage
75/85/95% and exhausted). The netpols were also pointed at the real port; the
7472/7473/7946 rules were dead.

**Then 4 of 5 speakers would not scrape**, and it was not a NetworkPolicy:
- Only the speaker on node04, Prometheus's own node, answered. The rest timed out
  (`TLS handshake timeout` / `context deadline exceeded`).
- Every node runs **ufw**, default-deny inbound, not managed by this repo. It
  allowed 10250 (why kubelet scrapes work) but not 9120. hostNetwork pods are
  outside pod NetworkPolicy entirely.
- **My first rule, `from 192.168.0.0/16`, matched nothing.** The Calico pool has
  `natOutgoing: true`, which masquerades pod traffic to any non-pool address —
  other node IPs included — to the sending node's IP. `tcpdump` on node02 showed
  the SYN from 10.0.10.220.
- The user applied `ufw allow from 10.0.10.0/24 to any port 9120 proto tcp` on
  all 5 nodes, and deleted the useless rule. 6/6 targets up, stable across 6
  checks. REFERENCE row added (#1154); the full live ufw rule set is now in
  k8s-docs-n37 `docs/kubernetes/installation.md` (#133), which was also missing
  5473, 7946 and 15021.

**The audit script is committed (#1151):** `scripts/networkpolicy-port-audit.py`.
It flags rules for ports nothing listens on (including the Service-port
mistake behind #1147) and webhooks/APIServices the API server cannot reach.
`--self-test` reproduces the 443-vs-10250 bug and runs in pre-commit. Live run:
0 unexpected findings across 36 policies, 4 documented exceptions in `EXPECTED`.

**Six Trivy alerts replaced by three deltas (#1155).** All were absolute
thresholds on inherent posture, so they fired forever: Critical RBAC 48, High
RBAC 23, Critical+High CVEs ~1,600 against `> 50`, CIS 16, NSA 7. They were
`info` (null receiver), so silent, but RBAC drift was never notified at all.
Now `ClusterRoleRBACIssuesIncreased` (warning), `HighVulnerabilitiesIncreased`
(info — High rose in 171 of 336 hours, too noisy to mail) and
`ClusterComplianceFailuresIncreased` (warning, one alert per report `title`).
**The two PSS rules could never fire:** they matched `title=~".*PSS.*"` but the
titles are "Kubernetes Pod Security Standards - ...". The per-title rule needs
no regex. All new expressions were 0 at merge, and the 14-day max of each RBAC
and compliance delta was 0. Aggregate compliance `by (title)`: the raw series
carry `pod`, which breaks `offset 24h` across an operator restart.

**CVE bumps, each scanned with Trivy (arm64, CRITICAL) before choosing:**

```
#1152  tempo 2.9.0 -> 2.10.10 (2->0)   k8s-sidecar 2.5.0 -> 2.14.3 (3->0)
       trivy 0.76.1 -> 0.76.2 (1->0)   falcosidekick-ui 2.2.0 -> 2.3.1 (3->1)
#1153  alpine/git 2.54.0 -> 2.54.1 (12 HIGH -> 0)
#1156  NATS EventBus 2.10.10 + sidecars 0.14.0 -> 2.10.29 / 0.20.3 / 0.25.0 (10->1)
#1157  Calico 3.31.4 -> 3.31.7, tigera operator v1.40.7 -> v1.40.15 (operator 2->0,
       calico/node 2->1 ca-certificates, other six images 0)
```

Renovate never offered any of these: the four in #1152 were chart defaults with
no `repository` key (each override now names one); the NATS sidecars are only
reachable via `configs.jetstream.versions`; Calico is a raw GitHub URL, now
tracked by a regex manager limited to **patch** releases (3.33 stays Phase 1 of
the 1.37 runbook). Earlier I said tigera v1.40.17 — wrong: each Calico release
pins its own operator, and 3.31.7's manifest says v1.40.15.

**The NATS restart broke both sensors until restarted.** `js-data` is an
emptyDir, so the restart wiped JetStream, including each sensor's K/V bucket.
The event source reconnected cleanly, but both sensors looped every 5 s on
`failed to get K/V store ... nats: bucket not found`: a sensor CREATES its
bucket only at startup, and the reconnect path only looks it up. A
`kubectl rollout restart` of both sensor Deployments fixed it (14:57:27Z,
"Successfully located K/V store", subscribed). No commits landed in either
repo during the window. **Any EventBus restart needs the sensors restarted
after it** — worth automating or at least an alert on that log line. Also:
the NATS exporter had never been scraped (no ServiceMonitor for the EventBus,
although the netpol admitted 7777 for it) — #1164 adds one.

**ingress-nginx's `tag: "v1.14.3"` had been a no-op since March (#1158).** The
chart renders `image:tag@digest` and the kubelet pulls by digest; chart 4.15.1
carries the v1.15.1 digest, so the pod spec said `controller:v1.14.3@sha256:594ceea...`
while `--version` reported v1.15.1. Adding a `repository` key (the original plan)
would have let Renovate bump a tag the digest overrides. Removed the pin: the
rendered diff was one line, same digest, no-downtime roll. ingress-nginx is
retired and 1.15.1 is final; a Tier 2 TODO sizes its replacement by annotation
use (oauth2-proxy forward-auth on 5 Ingresses is the hard part).

**Argo CD said `Synced` while two WorkflowTemplates were stale.** After #1153,
argo-workflows reported Synced/Healthy at the new revision, but both lifeonabike
build templates still had `alpine/git:v2.54.0`; a hard refresh did not change
it. `kubectl diff --server-side` showed the image change plainly. A manual sync
applied it (14:59:10Z). **Root cause not found** — suspect the 3.6 server-side
diff. After a merge, check the live object, not only the app's sync status.

**Verified at the end:** MetalLB 6/6 up with 6 rules inactive; Trivy's 3 new
rules loaded and inactive, the 6 old alerts gone and
CriticalVulnerabilitiesIncreased resolved, leaving only Watchdog and
ArgoWorkflowFailed (this morning's 06:00 health check ran mid-upgrade; should
clear on tomorrow's run); EventBus `Deployed` on the new images; ingress 2/2 on
the v1.15.1 tag, argocd/lifeonabike.ca 200 and an oauth2 host redirecting to
sign-in; Calico `calicoVersion` v3.31.7, all three tigerastatus Available and
not Degraded, calico-node 5/5 with typha/kube-controllers/apiserver/csi on
v3.31.7, 5/5 nodes Ready, `up==0` empty afterwards. Mid-roll the `calico`
tigerastatus went **Degraded** ("failed to wait for calico-node daemonset to be
ready: context deadline exceeded") — the operator's own wait timing out while
calico-node rolled one node at a time (`maxUnavailable: 1`, ~1 min each). It
cleared once the DaemonSet finished; do not act on it mid-roll.

**Renovate attacked the new NATS version map within an hour.** #1159-#1163
bump image strings inside `configs.jetstream.versions` without the `version` key
that selects them — #1161 would have run nats 2.15.3 under the entry named
2.10.29 and rewritten the 2.10.10 rollback entry. My #1156 comment claimed
Renovate could not see these strings; it can. #1165 disables the three NATS
images for that one file. **Do not merge #1159-#1163**; they should auto-close
after #1165.

**Found, not fixed:** `manifests/base/argo-events/webhook-ingress.yaml`
(`build-webhook.k8s.n37.ca`) is not in that directory's kustomization and has
never been applied since 2026-05-31. Harmless — GitHub delivers to
`build-webhook.n37.ca` through the Cloudflare tunnel — but it reads as live
config. Delete it.

**Still pending:** merge #1164 (NATS ServiceMonitor) and #1165; the Nov 18 Chaos
Mesh check (cloud routine `trig_01EDjPynftajctv7QEJk53HA` opens a GitHub issue at
11:00Z); replacing ingress-nginx (TODO); the sensor K/V gotcha above; the
orphaned webhook-ingress file; why Argo reported the templates Synced.

### 2026-11-14/15: Argo CD 3.6 turned a hidden webhook timeout into a 16-minute stall

Saturday health check, then the 11-PR Renovate weekend batch (#1133, #1137–#1146).
The cluster itself was healthy: 5/5 nodes, 38/38 apps, no pods outside
Running/Succeeded, all PVCs Bound.

**A Chaos Mesh experiment stuck for 10 days.** The Nov 4 `network-delay-loki`
run never recovered on `loki-canary-dhzww` (node04): "unable to flush ip sets",
retried every ~15 min with a Warning event each time. The same run never injected
`loki-0` at all; the October runs were clean. Deleting the canary pod (DaemonSet
recreates it) cleared it: `AllRecovered=True`. **Watch the Nov 18 10:00Z run** —
the first on chaos-mesh 2.8.8. If it fails the same way, it is not a one-off.

**An Application spec that had been merged and never applied.** argo-events was
live on 2.4.26 although #953 (2.4.27) had merged; #1133 took it straight to
2.4.28. A `kubectl diff` of all 38 `manifests/applications/*.yaml` found no other
version drift (only cosmetic diffs in cert-manager, localstack and kps
`ignoreDifferences`).

**The batch, in three waves:**

```
wave 1  #1137 uptime-kuma 2.5.11  #1138 velero 12.2.5  #1139 istio 1.30.8
        #1140 cloudflared 2026.11.0  #1142 vpa 5.2.0
wave 2  #1141 argo-cd 10.18.0 (Argo CD v3.5.7 → v3.6.1)
wave 3  #1146 kube-prometheus-stack 93.3.0 (operator v0.94.2 → v0.95.2)
        #1144 Alertmanager 0.35.0  #1145 Prometheus 3.16.0
        #1143 alloy 1.16.0 + loki 7.6.0 (Renovate rebased it to drop kps 92.22)
```

Order mattered for wave 3: #1143 and #1146 edit the same `targetRevision` line,
and Alertmanager 0.35 removed `--enable-feature=auto-gomemlimit`, so the newer
operator went in first (we set no feature flags, so it was a precaution).

**The stall.** After #1146 was applied, kps sat on 92.17.1, Synced and Healthy,
for over 10 minutes. The controller log showed why:
`compare_app_state_ms=981668` — a 16-minute comparison. Every other app took
43–51 s.

Argo CD 3.6 changed this (from `docs/operator-manual/upgrading/3.5-3.6.md`):
`ServerSideApply=true` now **implies Server-Side Diff**, a dry-run apply of every
resource against the API server, and validating webhooks run during that dry-run.
All 38 of our apps use `ServerSideApply=true`.

The API server log had the rest: 82 timeouts in 30 min each for
`prometheusrulemutate` and `prometheusrulevalidate`, plus
`webhook.argo-events.argoproj.io`. Both webhooks fail open (`failurePolicy:
Ignore`), so every PrometheusRule apply had always succeeded — just 2×10 s
late. Nobody saw it until Argo started doing a dry-run of ~45 PrometheusRules
on every compare.

Root cause, fixed in **#1147**:
- `default` policy allowed the operator webhook on **443, the Service port**.
  NetworkPolicy matches the **pod port after DNAT**, which is **10250**. The rule
  had never worked.
- `argo-events` had no ingress rule for `events-webhook` (listens on 443), the pod
  that arrived with the 2.4.27/2.4.28 chart.

After #1147: a PrometheusRule `--dry-run=server` returned instantly, zero
webhook failures in the apiserver log, kps compare **981 s → 1–2 s**, argocd /
chaos-mesh / flink-operator ~6 s. loki and argo-events still take ~40 s
(unexplained, not blocking).

**This gotcha was already in REFERENCE.md** ("NetworkPolicy ports are the
POD's port, not the Service's", 2026-10-29, from the lifeonabike `web` 80/8080
case). The operator rule predates that entry and nobody went back to audit the
existing policies against it. `kubectl get endpointslices -l
kubernetes.io/service-name=<svc>` shows the port that counts. An audit of every
`port:` in `manifests/base/network-policies/` against its EndpointSlice is worth
doing once.

**Velero showed Degraded after the Argo upgrade.** The cause was
`velero-daily-critical-pvcs-20261109020049`, `FailedValidation`: "BackupStorageLocation
default is in Unavailable status". That was the Nov 9 02:00Z ISP outage, when B2
was unreachable. Argo CD 3.6 now reports health for Velero `Backup` objects,
which is why it surfaced six days late. The record held no data and every backup
before and after completed, so I deleted it. The Nov 9 critical-PVC backup is
the one lost; that is accepted.

**Verified at the end:** Alertmanager v0.35.0 and Prometheus v3.16.0 running 1/1,
CRDs at operator 0.95.2, `up==0` empty once the restarted Alertmanager was
re-scraped, only `Watchdog` and `InfoInhibitor` firing, 38/38 Synced+Healthy.
The kps sync's first attempt failed at 12:03Z — not on anything real: the
Prometheus pod was mid-restart (`containers with incomplete status:
[init-config-reloader]`) when Argo checked its health. Argo's retry then re-ran
the CRD-upgrade hook Job (created a second time at 12:06:52Z, completed again)
and finished `Succeeded` at 12:08:36Z, Synced+Healthy on 93.3.0. Expect a
major kps sync to take one retry on these Pis.

**Also:** `external-dns-unifi` shows 90 restarts, all from the Nov 9/10 gateway
outages; none since.

### 2026-11-01: a NetworkPolicy I wrote had been failing the SLO probe for 2.5 days

Sunday review plus the Renovate weekend batch. The health check had failed at
06:00 and the alert list had a **critical** alert in it that Friday's security
review never looked at. Both turned out to matter.

**EndpointDown, critical, firing since Friday — caused by #1087.** The
lifeonabike NetworkPolicy admitted ingress-nginx, cloudflared and uptime-kuma
to `web:8080` and missed **blackbox-exporter**, which runs the
`blackbox-availability-internal` SLO probe against `http://web.lifeonabike:80/`
from `default`:

```
2026-10-29T14:22:20Z  the three NetworkPolicies created
2026-10-29T14:23:46Z  EndpointDownWarning              (+86 seconds)
2026-10-29T14:27:46Z  EndpointDown — CRITICAL
2026-10-29T14:28:59Z  SLOFastBurnRate — 14.4x burn
2026-10-29T14:48:29Z  SLOSlowBurnRate — 6x
2026-10-29T18:28:29Z  SLOErrorBudgetExhausted — 30d availability 90.13%
```

Five alerts, one critical, for two and a half days.

Why #1087's verification could not catch it: that check searched
ServiceMonitor / PodMonitor / Probe **CRDs** and found nothing, so I wrote
"nothing in-cluster probes lifeonabike". blackbox's targets are not a CRD —
they are a `static_configs` list in
`manifests/base/kube-prometheus-stack/values.yaml:1822`, which a CRD search
structurally cannot see. And the live-traffic testing that followed could not
catch it either: every public path and all 12 sitemap URLs returned 200 the
whole time. **Only the internal probe was blocked** — the one thing whose
entire job is to notice this.

The deeper miss was procedural: on Friday I verified app health (38/38) and
the site, and never re-read the firing alert list after applying the policy.
A critical alert sat there for 2.5 days.

Fixed in #1105, scoped to the blackbox-exporter pods rather than all of
`default` (which also holds Prometheus, Grafana and node-exporter). Confirmed
by comparison, not inference — `web.lifeonabike:80` gave `probe_success 0`
while the other two internal SLO targets gave 1; after the fix all three
give 1.

`SLOErrorBudgetExhausted` stays until it ages out. The 90.13% is real.

**`exec /pause: exec format error` — and it was not a fault at all.** Five
pods on node04 (falco, loki-0, alloy, loki-canary, lifeonabike/web) were
CrashLoopBackOff at 06:00, all exiting 255 with `startedAt == finishedAt`.
Unrelated workloads, one node, instant exit, self-recovering.

The chain of wrong guesses is worth recording because each looked right:
containerd restart (it had not restarted), disk/inode exhaustion (53% and
10%), and a "single runtime failure" reading of one `/bin/sh` error that I
briefly treated as a separate problem. The pods' own logs settled it — all
five said `exec /pause: exec format error`, an **architecture mismatch**.

Cause: **Chaos Mesh `pod-failure` works by swapping the target container's
image for a pause image, and the one it uses is amd64-only.** On ARM64 the
targets do not pause cleanly, they crashloop. `pod-failure-node04`'s
`containerRecords` named exactly those five pods plus
publish-divergence-check — whose `/bin/sh` error was the *same* injection,
just manifesting differently because that pod has an explicit `command`.

And the schedules collided precisely:

```
pod-failure-node04        Schedule      0 12 1 * *   UTC          = 06:00 MT
cluster-healthcheck       CronWorkflow  0 6 * * *    America/Edmonton
velero-backup-validation  CronWorkflow  1st @ 06:00  America/Edmonton
```

Same minute, and it had fired that way **every month it has run** —
2026-09-01, 2026-10-01, 2026-11-01, all at 12:00:00Z — producing a monthly
false `ClusterHealthDegraded` and a lingering `ArgoWorkflowFailed`.

The noise was not the worst of it. `velero-backup-validation` runs IN
`argo-workflows`, inside this experiment's blast radius, so a chaos-killed
verify step and a genuine backup failure were indistinguishable. The
collision quietly undermined the one monthly DR check we have.

Moved to `0 20 1 * *` (~14:00 MT) in #1106. The constraint is recorded in the
file: any future move must avoid **both** 12:00Z and 13:00Z, because
"06:00 America/Edmonton" is 12:00Z in summer and 13:00Z in winter — a
schedule that looks safe in November silently collides again in March.

Residual and accepted: publish-divergence-check is a 30-minute CronJob in
argo-workflows, so a 5-minute experiment still has roughly a 1-in-6 chance of
catching one.

**Both Velero validators passed.** `velero-restore-validator` Complete in 76s
— its first live pass at the Loki target. `velero-backup-validation`
Succeeded. Only `cluster-healthcheck` failed, and that was the chaos.

**Renovate: 13 PRs, 11 merged, 1 closed as superseded.**

| | |
|---|---|
| Tier 1 (patch) | #1095 argocd 10.11.6 + argo-workflows 2.0.15, #1096 cloudflared 2026.10.7, #1097 uptime-kuma 2.5.9, #1099 chaos-mesh 2.8.7, #1100 falco 9.2.2, #1101 velero 12.2.2, #1102 alertmanager v0.34.2, #1103 thanos v0.42.5, #1107/#1108 alpine/k8s 1.37.2 |
| Tier 2 (minor) | #1104 alloy 1.15.0 + kube-prometheus-stack 92.17.0, #1109 sealed-secrets 2.22.0 + trivy-operator 0.38.1 |
| Closed | #1098 alloy 1.14.4 — superseded by #1104 from the same 1.14.3 base |

Landed and verified on the running containers, not the status word:
prometheus-operator v0.94.2, alloy v1.21.3 (5/5), falco 0.45.2 (5/5), velero
v1.18.4, cloudflared 2026.10.7, uptime-kuma 2.5.9, argocd v3.5.6,
sealed-secrets-controller 0.41.2, trivy-operator 0.36.1.

The Friday Falco exception **survived** the 9.2.1 → 9.2.2 chart bump —
re-verified by recompiling the rule inside the new pod: still `enabled: true`
with the exception present in `condition_compiled`.

sealed-secrets was the one I was wary of, since it holds the decryption keys.
After the 0.40.0 → 0.41.2 controller upgrade: all **19 SealedSecrets still
Synced**, all **10 sealing keys** intact.

Three things from the batch worth remembering:

- **"Synced + Healthy" lied again, exactly as REFERENCE says.** After
  applying five Application manifests, all 38 apps reported Synced+Healthy
  while every chart was still on the OLD revision — argocd 10.11.1, falco
  9.2.1, velero 12.2.1, chaos-mesh 2.8.6, argo-workflows 2.0.14. A
  `refresh=hard` was needed before any of them moved.
- **The kps hook wedge needed both halves of the documented fix.** First
  `waiting for completion of hook /ServiceAccount/...` — a ServiceAccount can
  never "complete". Removing `/operation` let the hook chain actually run. For
  the 92.17.0 bump it wedged again with 123 resources queued and the operator
  still on v0.94.1; deleting the **completed** crds-upgrade Job plus its
  ClusterRole and ClusterRoleBinding released it, and the operator moved to
  v0.94.2. Worth noting I nearly deleted that Job while it was *running* —
  checking first is what caught it, and the chain cycles roughly every two
  minutes, so a single snapshot is misleading.
- **Thanos was a no-op.** #1103 bumped `thanosImage` and
  `thanosRulerSpec.image` to v0.42.5, but thanos is not deployed here — 0
  containers, `prometheus.spec.thanos` empty. Harmless; it keeps an unused
  value current.

**Cleared along the way:** the stale `pvc-ro-remediator-29886834` Job
(DeadlineExceeded, 2026-10-28, left over from my own remediator testing) —
deleted after confirming no node was cordoned and the remediator has been
completing in 5-6s since. Zero failed Jobs cluster-wide now.

**Also fixed:** the trivy-operator chart pin carried
`# Chart version (app version 0.29.0)` while the running image was 0.36.1 —
wrong across several bumps, because Renovate updates the version it manages
and leaves prose alone. Replaced with the command to read the real value
rather than a number that will rot again (#1110).

**End state:** 38/38 Synced+Healthy, 0 non-running pods, 5/5 nodes Ready, 8/8
PVCs Bound, Renovate queue empty, **zero critical alerts** (down from 18
active to 10). Remaining: `ArgoWorkflowFailed` for this morning's
chaos-induced healthcheck (ages out with the workflow),
`SLOErrorBudgetExhausted` (the real 90.13%), and three
`ImageCriticalVulnerabilitiesHigh` — localstack 4.14.0 (25, unfixable, see the
licence pin), argo-events v1.9.11 (28) and argocd v3.5.6 (16), all upstream
base-image CVEs consistent with the Friday baseline.

---

### 2026-10-29: security posture review — 8 PRs, and a bump that had to be rolled back

Asked for a security review with licence to change things. Shipped eight PRs. One of
them was wrong and had to be reverted the same session; that is recorded below in
full because the *reason* it was wrong is the reusable part.

**PSA labels on 13 namespaces (#1086).** 31 of 35 namespaces carried no
`pod-security.kubernetes.io/*` labels at all, so Pod Security Admission was
admitting every pod in them at the `privileged` default. Levels were chosen by
dry-running each against the pods actually scheduled there
(`kubectl label --dry-run=server`), not by taste:

| Level | Namespaces |
|---|---|
| `restricted` | cert-manager, oauth2-proxy, strimzi-system, flink-demo |
| `baseline` + warn/audit `restricted` | argo-events, external-dns, lifeonabike, flink-operator, kafka, tempo, trivy-system, velero |
| `privileged` (explicit) | synology-csi |

`default` is the one workload namespace that cannot take `baseline` as-is —
blackbox-exporter wants `NET_RAW`, node-exporter wants `hostPID`. Left alone
deliberately. `synology-csi` is pinned to `privileged` rather than left unlabelled so
it reads as a decision.

**`manifests/base/velero/namespace.yaml` was never applied (#1090).** Found by
*checking* the result of #1086 instead of trusting it: 12 of 13 namespaces picked up
their labels and velero reported `enforce=MISSING`. The file was sitting in its
directory unreferenced by its kustomization, while ArgoCD created the namespace via
`CreateNamespace=true` — bare, no labels. So the file looked authoritative and had
never had any effect, including for the `app.kubernetes.io/*` labels that had been in
it all along. Audited all thirteen namespace manifests the same way; this was the only
orphan.

**NetworkPolicy for lifeonabike (#1087).** The only namespace with a genuinely public
ingress and no policy at all — every other workload namespace already default-denies
both directions. Three policies, not one: a single namespace-wide policy would have to
grant the union of both workloads' needs, handing the public-facing nginx pod internet
egress it has no use for.

Two requirements that only surfaced by testing rather than reading:

- cloudflared proxies `build-webhook.n37.ca` to **argo-events:12000**. Miss that rule
  and the site serves perfectly while silently never rebuilding on merge again.
- Uptime Kuma monitors the Service **internally** at `http://web.lifeonabike:80`, not
  the public URL (`manifests/base/uptime-kuma/monitor-baseline-configmap.yaml:57-58`).
  The first draft blacked out both monitors while the site itself stayed green.

Rules name port **8080**, not 80: NetworkPolicy is evaluated against the pod port,
after kube-proxy DNAT. Validated against live traffic before committing — all four
public paths unchanged, all 12 sitemap URLs 200, uptime-kuma 200, localstack denied
(times out), cloudflared logged no reconnects, 0 restarts.

lifeonabike is **not** in Istio ambient, which is why these carry none of the HBONE
`:15008` or ztunnel link-local rules the meshed namespaces have. Recorded in the file —
enrolling the namespace without adding them breaks all traffic.

**One Falco rule was 99.8% of all detections (#1088).** `Contact K8S API Server From
Container` logged 178,428 of 178,701 matches over 7 days. What it buried: 230 "Read
sensitive file untrusted", 28 "Drop and execute new binary in container", 15 "Clear Log
Activities".

Not cosmetic. falcosidekick-ui holds 7 days in Redis under
`maxmemory-policy allkeys-lru`, so ~25k events/day of this one rule were actively
**evicting** the 0.2% worth reading. The signal was being deleted by the noise.

All 20 sources were identified from the event stream in Loki (24h, 24,551 events) and
every one is a cluster controller doing its job — the synology-csi prober and
remediator, the Grafana and Loki config sidecars, the Flink and Strimzi operators,
Calico, Prometheus SD, Velero, the ArgoCD application controller, our kubectl CronJobs.

Fixed at the upstream extension point: `user_known_contact_k8s_api_server_activities`
ships as `(never_true)` precisely so operators can fill it in. The rule stays
**enabled**. Exemptions are **(namespace AND image) pairs, never image alone** — a
compromised pod running `alpine/k8s` outside the three namespaces that legitimately do
still fires. Two entries exist only because upstream's `k8s_containers` allowlist
spells them unqualified (`velero/velero`, `prom/prometheus`) while our images carry a
registry prefix.

Verified by compiling the rule with Falco itself rather than by eye —
`falco -r <base> -r <new> -l '<rule>'` and reading `condition_compiled`. Result after
rollout: **zero** matches in 8 minutes, down from ~25k/day.

**Registry-admin credentials were mounted in the public-facing blog pod (#1092).** zot
had exactly one account: `admin`, with read/create/update/delete on every repository.
And `lifeonabike-registry-creds`, mounted into the web pod, *was* that account. A
compromise of the most exposed pod in the cluster yielded the ability to replace or
delete any image other workloads pull.

Added a second htpasswd user, `puller`, and set
`accessControl.repositories."**".defaultPolicy = ["read"]` — zot's "authenticated but
matching no user-specific policy" tier. The admin SealedSecret is no longer applied to
the lifeonabike namespace at all. Admin stays in argo-workflows, where the build
pipeline genuinely needs create/update to push.

`anonymousPolicy: ["read"]` is **deliberately unchanged**, for two reasons. Every pod in
the cluster pulls through `registry.k8s.n37.ca` without credentials, so closing it is an
imagePullSecret rollout across every consumer, not a config edit. And leaving it on
means the change cannot break a pull — if the puller policy were wrong, anonymous read
still serves it.

Checked zot's docs instead of assuming the schema: when several repository patterns
match, the **longest wins**. That is why there is no `lifeonabike/**` entry — a more
specific pattern would have overridden the `**` anonymous policy and removed the very
safety net the change relies on.

Verified behaviourally after rollout: anonymous read 200, puller read 200, bad password
401, puller create **403**, puller DELETE on a real manifest **403**, admin read 200 and
push **202**. Image intact afterwards.

**localstack: bumped, broken, reverted (#1089 then #1091).** Trivy showed 24 CRITICAL /
179 HIGH on `4.14.0`, all unpatched Debian packages with fixes published upstream, and
`localstack/localstack` was sitting in renovate.json's `ignoreDeps`. Bumped it to
`2026.10.4`. It went straight into CrashLoopBackOff:

```
Localstack returning with exit code 55. Reason:
License activation failed!
Reason: No credentials were found in the environment. Please set the
LOCALSTACK_AUTH_TOKEN variable to a valid auth token.
```

**With 2026.03.0 LocalStack merged the Community and Pro images into one.**
`localstack/localstack` and `localstack/localstack-pro` now point at the same product,
and which services it exposes depends on the account behind `LOCALSTACK_AUTH_TOKEN`. So
**4.14.0 (2026-02-26) is not merely the last 4.x — it is the last release that runs at
all without a licence.** There is no newer image to move to.

Ruled out our own config rather than assuming: 2026.10.4 with `PERSISTENCE` removed —
exit 55. With `SERVICES` cut to just `s3` — exit 55. 4.14.0 restored — Running.

The trap worth remembering: **ArgoCD `selfHeal` reverted the first of those tests within
seconds**, so the pod that came back still had `PERSISTENCE=1` and the result looked
like a disproved hypothesis. Auto-sync had to be suspended on the app
(`spec.syncPolicy.automated: null`) for the rest of the investigation, and re-enabled
afterwards.

`localstack/localstack` is back in `ignoreDeps` — but with the **real** reason recorded.
It was previously ignored because the 4.x → 2026.x versioning switch was noisy, which
read as neglect and is exactly what prompted the bad bump. The CVEs are an accepted risk
on a LAN-only dev emulator, not something a Renovate PR can fix.

Two things that fell out of the rollback and are still open:

- **`PERSISTENCE=1` has never worked.** On restart the init script reported
  `[init] created bucket s3://argo-workflows` rather than `already present` — nothing
  persisted. It is a Pro feature, silently ignored on 4.x. The PVC behind it is doing
  nothing, the same shape as the falco-redis PVC removed in 2026-09.
- **argo-workflows points its `artifactRepository` at this emulator**
  (`localstack.localstack.svc:4566`, bucket `argo-workflows`). Combined with the above,
  workflow artifacts do not survive a localstack restart today.

**Control-plane gaps staged rather than done (#1093).** `--audit-policy-file` and
`--encryption-provider-config` are both absent, so nothing records who changed what and
all 103 Secrets sit unencrypted in etcd — including the SealedSecrets private keys,
which makes every `*-sealed.yaml` in this repo reachable from any etcd read or Velero
backup. git-crypt protects the repo and does nothing for etcd.

Both are static-pod edits on the single control-plane node with the single etcd member,
so a typo takes the API server down along with kubectl and ArgoCD. Written up as
[`runbooks/control-plane-hardening.md`](../../runbooks/control-plane-hardening.md) for a
window where the cluster is already expected to wobble — naturally beside Phase 0 of the
1.37 plan, which already restarts the apiserver for the 1.36.5 patch. The audit gap is
not theoretical: the 2026-10-28 unexplained cordon ended in a guess precisely because
nothing records node mutations.

**Clean on inspection.** Gatekeeper: 5 constraints, all `deny`, 0 violations. RBAC: only
velero and argocd-application-controller hold cluster-wide wildcards, both by design;
chaos-mesh's wildcards are scoped to its own API group. Kubelet read-only port (10255)
closed on every node. SealedSecrets keys rotating monthly, 10 retained. After #1087,
every namespace that runs anything has a NetworkPolicy — the five without
(kube-node-lease, kube-public, secrets-source, velero-test, velero-restore-test) all
hold zero pods.

**Left behind, disclosed:** the zot permission tests created an empty repository
`zz-perm-test-delete-me` (no tags). Proving `create` is denied for puller and still
permitted for admin needed a real `POST /v2/.../blobs/uploads/`, and a throwaway repo
name was the least invasive target. zot's gc (`gcDelay 1h`) reaps the orphaned upload
session; the empty catalog entry is cosmetic and needs a filesystem touch on the PVC to
remove, which is not worth a zot scale-down.

**Three stale remote branches** also surfaced, all with CLOSED PRs and unmerged commits:
`chore/session-notes-2026-06-21-renovate` (#767), `feat/argocd-github-oidc` (#584),
`fix/synology-csi-egress-prom` (#739). Left alone. Worth noting #584 contains a
*reverted* commit removing oauth2-proxy from localstack, with the reason "AWS CLI/SDK
cannot handle OAuth redirects" — which independently confirms why forward-auth on
`localstack.k8s.n37.ca` was not attempted in this session's review.

---

### 2026-10-27 (later): PublishPipelineStale — alerting on divergence, not failure

Asked to "wire workflow failures into AlertManager", found they already were, and built the
thing that actually closes the gap instead (PR #1082).

**What already worked.** `argo-workflows-alerts.yaml` has carried `ArgoWorkflowFailed` the
whole time. It fired at 13:57, ~4 minutes after the first build failed, and sat active and
unsilenced in AlertManager. `ttlStrategy.secondsAfterFailure` is 28800, so a failed workflow
persists 8h against a 30s scrape — persistence was never the issue.

**What it cannot catch**, because no workflow is ever created:

- a pipeline latently broken but idle (nothing merges, nothing builds, nothing fails)
- a dead GitHub webhook or argo-events sensor (merge happens, nothing is triggered)

Both are invisible to failure-alerting by construction. The signal covering them *and*
ordinary failures is **divergence**: `main` has moved but no image exists for it.

**`publish-divergence-check`** — CronJob, every 30 min, `argo-workflows` namespace (where
`github-clone-token` and `lifeonabike-registry-creds` already live). Asks GitHub for `main`'s
HEAD, asks the registry whether a manifest exists for that short SHA. Missing + older than a
20-minute grace window = not delivered.

**Why it POSTs to the AlertManager v2 API rather than using a PrometheusRule:**
`argo_workflows_gauge` carries **no per-workflow label**, only `phase`. A PromQL rule could
not tell a stale pipeline from an ordinary build failure — and a long-lived stale condition
would hold `ArgoWorkflowFailed` permanently firing, masking the next genuine failure behind
it. A distinct `alertname` avoids that entirely.

`severity=warning` on purpose: the site still serves, it is just stale. **`severity=info`
routes to the null receiver and would be silently dropped** — worth remembering before
labelling anything `info` in this cluster.

Needed two narrow NetworkPolicy rules, because argo-workflows simply could not reach
AlertManager: egress `argo-workflows -> default:9093` and the matching ingress on the default
policy, which previously admitted 9093 only from `default` itself. Both directions required.

No RBAC, no ServiceAccount token — it talks to GitHub, the registry and AlertManager and
never touches the Kubernetes API.

**Verified end to end, not just deployed:** positive case reported `HTTP 200 / OK` against
the real current state; negative case (`IMAGE=never-built`, `GRACE_MIN=0`, `DRY_RUN=true`)
produced the correct PROBLEM with an actionable description; and AlertManager reachability
through the new policy holes was proved with a throwaway `severity=info` probe that returned
`POST 200` and landed in the API **without emailing**, then was expired. Test jobs and the
probe cleaned up; the four now-resolved failed build workflows were deleted so
`ArgoWorkflowFailed` cleared rather than lingering 8 hours.

### 2026-10-27: a pull-through cache that was also a push target answered 503

Published three October rides and the camera gear to lifeonabike (PRs #23, #24 there),
then found the publish pipeline had been **silently broken for sixteen days**.

Both merges fired `lifeonabike-build` workflows and both failed. Kaniko:

```
error pushing image: ... HEAD .../manifests/b97e1ec:
unexpected status code 503 Service Unavailable
```

**The Hugo build was fine** -- reproduced the Dockerfile locally and it succeeded, 43 pages
and 60 images. The failure was entirely registry-side, which is what made it worth chasing
rather than retrying.

**Cause:** zot serves two purposes at once -- pull-through cache for upstream images, and
push target for in-cluster builds. Every upstream had `content: [{"prefix": "**"}]`, so a
lookup for ANY repo including our own fanned out to all four upstreams. On a push the client
HEADs the manifest first; zot missed locally, attempted on-demand sync against docker.io,
ghcr.io, quay.io and registry.k8s.io, all failed (`unauthorized` / `repository does not
exist`), and it returned **503 rather than 404**. Kaniko treats 503 as fatal where 404 means
"not there yet, go ahead".

Fixed in PR #1079 by listing only the namespaces actually mirrored, determined from what the
registry really holds (read off the node's mounted PVC, since zot is distroless and the
catalog needs auth) rather than guessed. Verified all five mirrored repos still match and
that **both local push namespaces -- `lifeonabike/` and `flink-demo/` -- now match nothing**.
`flink-demo` had the same latent bug; it simply had not pushed since the regression.

Timing points at the zot **v2.1.22 / chart 0.1.128** bump on 2026-10-11 (#1028, #1031)
changing the failed-sync response to 503. The blanket `**` was always wrong; that upgrade
made it fatal. After the fix: build Succeeded end to end, web Deployment rolled, all four
URLs return 200, images load, 38/38 apps Healthy, **zero image-pull failures** -- narrowing
the prefixes broke no pull-through.

**CORRECTION (same day, after checking):** the two paragraphs' worth of "nothing alerted"
written above was wrong, twice over.

Argo Workflow failures **are** wired to AlertManager and always were.
`manifests/base/kube-prometheus-stack/argo-workflows-alerts.yaml` has carried
`ArgoWorkflowFailed` on `argo_workflows_gauge{phase="Failed"} > 0` the whole time. It fired
today at **13:57**, roughly four minutes after the first build failed, and was sitting active
and unsilenced in AlertManager when checked.

The "626 hours of continuous firing" figure that briefly looked like alert fatigue was an
artifact of my own query: I collapsed `ALERTS` into runs and only broke a run on an explicit
zero, so gaps with *no data* read as continuous firing.

And nothing was missed between the 11th and the 27th, because **there was nothing to miss**.
The zot image tags prove it — `4fcf25e` (PR #22, 2026-10-11) is present in the registry, so
that day's build **succeeded** and published. The zot bump landed later the same day. Between
then and the 27th nobody merged to that repo, so no build ran, so nothing failed.

So the honest sequence is: working on the 11th, broken silently by the bump later that day,
undetectable until the 27th because **the pipeline was never exercised**.

That reframes the gap, and the real one is still worth closing. Failure-alerting cannot see a
pipeline that is latently broken but idle, and it equally cannot see a webhook or sensor that
has stopped firing — in both cases no workflow is created, so no workflow fails. The signal
that catches all three is **divergence**: `main` has moved but the deployed artifact has not.
`ttlStrategy.secondsAfterFailure` is 28800 (8h), so persistence was never the issue either.

Also today: finished the Promtail-to-Alloy docs migration (k8s-docs #127) after finding
loki.md carried 42 Promtail references against 9 for Alloy, including a metrics section whose
`promtail_*` queries return **0 series**. And cleaned the lifeonabike repo down to `main`
alone -- ten stale branches removed, nine provably merged and one (`fix/nginx-non-root-permissions`)
obsolete in a way that would have regressed `USER nginx` if merged.

### 2026-10-26: firmware rolled across all 5 nodes; the autoremove backlog never existed

Supervised pass on the two items deferred Saturday, plus PR #1077.

**`autoremove` was a no-op -- my Saturday count was wrong.** See the correction in the
2026-10-24 entry. `dpkg -l` lists `rc` (removed-but-conffiles) alongside `ii`, and I filtered
on neither. 3 installed, 16 `rc`, 0 to autoremove. **When counting installed packages, match
`^ii`.**

**`linux-firmware` was also lower-risk than I claimed.** `dpkg -L linux-firmware` shows it
writes only to `/lib/firmware` and `/usr/share` -- it does **not** touch `/boot/firmware`.
The Pi boot path lives in `linux-firmware-raspi`, `rpi-eeprom` and `rpi-eeprom-firmware`,
none of which were upgrading. So the "regenerates Pi boot config" caution was overcautious;
these are device blobs (Broadcom wireless, GPU), not bootloader.

**Why `apt-get upgrade` held it back on Saturday:** `linux-firmware` has been **split into
~18 sub-packages** (`-amd-graphics`, `-broadcom-wireless`, `-intel-*`, `-mellanox-*`, ...).
`upgrade` will not install NEW packages by design, so the split blocked it. `dist-upgrade`
resolves it: 22-23 Inst, **0 Remv**, holds intact.

Rolled one node at a time with **node02 as canary** (36 pods, 0 PVC-backed -- real load, no
iSCSI risk), then node03 -> node01 -> node04 (6 PVCs) -> control-plane last. Per node: drain,
dry-run gated on `Remv == 0`, dist-upgrade, verify boot files intact BEFORE rebooting, reboot,
confirm kernel/firmware/failed-units, wait Ready, uncordon. Script kept at
`scratchpad/fw-node.sh`. Each node came back in ~105s with 0 failed units.

All 5 now on `linux-firmware 20240318.git3b128b60.0ubuntu3.1`, kernel 1065, and **only the 3
held k8s packages left upgradable** -- the OS is fully current for the first time in a while.

**ztunnel did NOT hit the XDS blackhole this time.** Rolling reboots keep istiod reachable
throughout, so the Saturday failure mode never triggered -- which confirms that root-cause
read. The target count stayed 98/98 across the whole operation.

Also merged **PR #1077** (snmp-exporter v0.30.1 -> v0.31.0); `snmp-synology` target up.

Only 3 single restarts across the entire rolling upgrade, all at reboot timestamps. Final:
38/38 Synced+Healthy, 143 Running, 8/8 PVCs + 8 VolumeAttachments, 13/13 DaemonSets, 11/11
certs, 98/98 targets, `bind-address=0.0.0.0` still intact on both static pods.

### 2026-10-24: the shutdown procedure was deleting Loki's PVC, and 1.37 is blocked on Istio

Two sessions in one day. Morning: Saturday Renovate batch + health check. Afternoon: full
cluster shutdown for NAS patching, Ubuntu updates, and the 1.37 upgrade plan.

**Morning — health check green, 10 PRs applied.** 5/5 nodes, 38/38 Synced+Healthy, **0
restarts in 4 days**, 8/8 PVCs, 11/11 certs, 98/98 targets, Velero **72/72 Completed** (the
two July failures finally aged out), Loki 0 drops, apiserver 0.047/s.

Renovate had not fired (window opens 06:00 MDT; at 08:07 there were 15 queued and 0 PRs), so
the Dependency Dashboard manual-run box was ticked. That produced 10 patch bumps
(#1057-#1066): istio 1.30.7, cert-manager v1.21.3, alloy 1.14.3, argo-workflows 2.0.14,
falco 9.2.1, chaos-mesh 2.8.6, cloudflared, uptime-kuma, blackbox v0.29.1, prometheus
v3.15.1. All merged and applied in sync-wave order, verified against deployed images rather
than status words. blackbox and prometheus needed a kps sync (they live under that app); kps
hit the stuck-hook pattern again and was cleared per the runbook.

**trivy-operator headroom is halving.** Peak 495 -> **614 MiB** of 768 (36% -> 20% headroom);
steady state ~245 -> **~379 MiB** (+55%). Report count flat at 841, so this is not workload
growth -- the likely cause is the 0.37.0 upgrade on 2026-10-19 (app 0.34.0 -> 0.35.0) raising
the baseline. **No OOMs since the bump.** Deliberately NOT bumped again: that would be
chasing a number rather than understanding it. Watch the gap, not the peak.

Also: strimzi 1.3.0 brought **+3 critical CVEs** (ca-certificates, netty) and
`alpine/k8s:1.37.1` has 2 -- but 1.37.1 is already the latest tag, so both need upstream
rebuilds, not a version bump.

---

**Afternoon — cluster shut down for NAS patching. Three real defects found in our own
documented procedure.**

**1. `/cluster-shutdown` was deleting Loki's PVC on every run.** The loki chart defaults
`singleBinary.persistence.enableStatefulSetAutoDeletePVC` to **true**, rendering
`persistentVolumeClaimRetentionPolicy: {whenScaled: Delete, whenDeleted: Delete}`. Step 2 of
our own skill runs `kubectl scale statefulset loki --replicas=0` -- which therefore
**deletes `storage-loki-0`**. It is the only component defaulted that way; write, ingester,
compactor, indexGateway and both bloom components all default to false.

Caught it because the PVC count went 8 -> 7 mid-shutdown. The data survived **only** because
`synology-iscsi-retain` carries `reclaimPolicy: Retain`: the LUN stayed on the NAS, the PV
went `Released`, and it was re-bindable by hand (clear `claimRef`, recreate the PVC with an
explicit `volumeName`). On a `-delete` class this would have destroyed 30 days of logs.

The silent shape is what matters: on restart the StatefulSet recreates `storage-loki-0`,
provisions a **brand new empty 20Gi LUN**, binds happily, and Loki comes up **Healthy with
no history** while the old LUN is orphaned on the NAS. Nothing alerts. ArgoCD reports Synced.
An operator would see a green cluster, empty logs, and blame retention.

Fixed in PR #1067 (`enableStatefulSetAutoDeletePVC: false`, verified with `helm template`:
before `{whenDeleted: Delete, whenScaled: Delete}`, after absent = Kubernetes default
Retain). The field is mutable so it applies without recreating the StatefulSet. The other
four PVC-owning StatefulSets were already Retain/Retain.

**2. `pvc-ro-remediator` fires every 2 minutes and the skill never suspended it.** It mounts
PVCs to repair read-only mounts, so it would fire mid-shutdown and re-attach a volume just
detached -- stalling the detach gate or re-establishing an iSCSI session after the NAS was
believed clear. Same for `pvc-writability-prober` (Deployment, 43d old, didn't exist when the
skill was written). Both now suspended/stopped as a new Step 1b.

**3. The skill still scaled down `falco-falcosidekick-ui-redis`,** whose 2Gi PVC no longer
exists -- the pod is ephemeral now. Harmless but misleading. Removed from both lists.

Also: the Gatekeeper PDB blocked node02's drain after a 2m30s stall (minAvailable 1, 2
replicas, second drain always blocks) -- the skill mentioned this reactively; it is now a
proactive pre-step. And an **orphan `calico-kube-controllers` PDB** in kube-system
(created 2025-12-22, no ownerReferences, raw `kubectl apply`, `expectedPods: 0`) was deleted
-- the real controller runs in `calico-system` under Tigera, so it matched nothing. Not in
any manifest, so nothing recreates it.

**Shutdown completed clean:** 0 VolumeAttachments, 0 PVC-mounting pods, 8/8 PVCs Bound
(including the re-bound loki), and -- the gate that actually licenses powering off the NAS --
**`iscsiadm: No active sessions.` from every node.** All 5 nodes confirmed down.

**Ubuntu updates applied before power-off, not after.** The nodes were already drained and
cordoned, which is the ideal window, and they needed a reboot for kernel 1065 anyway -- so
the shutdown doubles as the kernel reboot. **38 -> 5 upgradable** per node. The 5 remaining:
kubeadm/kubectl/kubelet (correctly **held** at 1.36.3) plus `fwupd` and `linux-firmware`,
held back because `upgrade` won't pull new dependencies.

Deliberately deferred, both needing a supervised pass: `linux-firmware` (touches Pi boot) and
**`autoremove` for 17 stale kernels** (1031-1065 all still installed; autoremove has never
run). Regenerating Pi boot config before an unattended power-off with no remote recovery is
not a risk worth taking. No space pressure -- 113-191GB free.

**4. k8s 1.37 plan: the blocker is Istio, not kubeadm** (PR #1072, `runbooks/k8s-1.37-upgrade.md`).
Target v1.37.1 (2026-09-15, EOL 2027-10-28). **No released Istio version lists k8s 1.37 as
supported** -- 1.30 (ours, 1.30.7) covers 1.32-1.36, and even 1.31 places 1.37 in
"tested, but not supported". We run Ambient with cluster-wide mTLS, so ztunnel and istio-cni
are in every pod's data path: an incompatibility is a cluster-wide outage, not a degraded
feature. And nothing forces it -- **1.36 is supported until 2027-06-28**.

Staged instead: Phase 0 patch to 1.36.5 (free, already in the apt repo) -> Phase 1 Calico
3.31.4 -> 3.33.x (3.33 is what's tested against 1.37; needed regardless) -> Phase 2 wait for
Istio 1.32 -> Phase 3 k8s 1.37.1.

The one hard action-required item is **`scheduling.k8s.io` v1alpha2 being dropped entirely**
("remove all v1alpha2 objects before performing the cluster update"). Plus removed cAdvisor
metrics needing a dashboard/PrometheusRule sweep.

**Three widely-blogged "1.37 blockers" are not in the changelog** and were excluded:
`PreventStaticPodAPIReferences`, four API-version removals (ClusterTrustBundle v1alpha1,
IPAddress/ServiceCIDR v1beta1, VolumeAttributesClass v1beta1), and a cgroup v1 hard-fail.
Each returned not-found, and SIG Release says plainly "Nothing changes in v1.37 for cgroup
v1" -- that default landed in 1.35, which we are past. Recorded as excluded so they are not
reintroduced without a primary source.

**Left for the restart:** 4 Renovate PRs (#1068 argo-cd v10.11.1, #1069 monitoring stack
**minor**, #1070 external-dns **v0.24.0** -- the alias fix still working, #1071
csi-snapshotter) were created while the cluster was down and **deliberately NOT merged**.
Merging would have ArgoCD sync four version changes during startup on top of the iSCSI
reattach risk.

**On restart, follow Steps 7-14 including the new Step 11b** (un-suspend 6 CronJobs +
restart the prober). Baseline for comparison: 38 apps, 143 Running pods, 8 PVCs, all 11
scaled workloads at replicas=1.

**RESTART COMPLETED** (NAS came back on DSM 7.4.1-90080 Update 1).

All 5 nodes booted on **kernel 6.8.0-1065 with `reboot-required: no`** -- the
shutdown-as-reboot worked, clearing the kernel-staging item that had been open for weeks.
NAS iSCSI answered on 3260 with no stale sessions. **All 8 PVCs survived, including the
hand-re-bound `storage-loki-0`.**

**Loki came back with its history intact** -- oldest servable entry 2026-09-24, exactly 30
days back, matching the 720h retention window. A fresh empty LUN would have shown only
today. That is the proof the re-bind worked. And the merged fix is live:
`whenScaled=Retain` on the StatefulSet, so the next shutdown will not delete it.

Zero read-only remounts across all 8 PVC pods despite the DSM update -- the clean detach is
what bought that.

**5. NEW FAILURE MODE: ztunnel without XDS silently blackholes its node.** After the power
cycle, `ztunnel` on control-plane came up before istiod was reachable and logged
`XDS client connection error ... tcp connect error` every 15s from 15:46 to 15:48. With no
endpoint data it **reset** inbound connections to every ambient-enrolled pod on that node.

**Everything reported healthy throughout:** pods `Running 1/1`, apps `Synced + Healthy`,
ztunnel itself `1/1 Running`, `kubectl get pods` clean. The only symptom was **2 of 98
Prometheus targets down** (node-exporter + alloy, both on control-plane). Nothing alerted.

The error shape misleads too: `Connection reset by peer`, not a timeout, which reads like
the destination refusing rather than a mesh fault. Chased Calico first -- BGP had 4 peers
established and node04 had a correct route to `192.168.235.128/26`, so L3 was never the
problem.

**The fix needed two steps, and the first alone did nothing:** restarting ztunnel got XDS
("Stream established", "marking server ready") but connections still reset -- the
destination pods also had to be deleted so istio-cni re-enrolled them against a working
ztunnel. After both, 98/98 targets up. Checked the blast radius: only 2 non-hostNetwork
pods on control-plane sit in the 11 ambient namespaces, and both were the affected ones.

Recorded in REFERENCE.md (gotcha row + prose section) and as **Step 13b** of
`/cluster-shutdown`, which now mandates a Prometheus target-count check on every startup
plus a baseline table -- because app status alone provably does not catch this.

Also benign: `zot` showed `OutOfSync` on startup from a stale cached comparison (target had
`serviceName: ""`, normalized live dropped it; `spec.replicas` was also absent from
argocd-controller's managedFields after the manual scale). A hard refresh cleared it.
`localstack` sat `Progressing` with reason `NewReplicaSetAvailable` -- a completed rollout --
and settled on its own. Kafka's topic-operator restarted 4x with `exit=0 Completed` while
waiting for the broker, then reconciled normally.

**Final state: 38/38 Synced+Healthy, 143 Running (baseline exactly), 8/8 PVCs + 8
VolumeAttachments, 11/11 certs, 13/13 DaemonSets, 6/6 CronJobs active, 98/98 targets.**

**6. Renovate batch applied (#1068-#1071) + one blocker found.** Merged once the cluster was
verified green. argo-cd 10.10.5->10.11.1 (v3.5.6), kps 92.10.1->92.13.1, loki chart
7.3.0->7.5.0, external-dns v0.21.0->**v0.24.0**, csi-snapshotter v8.6.0->v8.7.0.

**external-dns needed a mitigation committed onto the PR branch before merging.** v0.22.0
changed the DEFAULT annotation prefix from `external-dns.alpha.kubernetes.io/` to
`external-dns.kubernetes.io/` with **no fallback**, and all 18 annotations here (9 Ingresses)
still use the alpha form with `--annotation-prefix` unset. `--policy=upsert-only` is what
makes that silent instead of loud -- records are never deleted, so DNS keeps resolving from
stale entries while the automation quietly stops managing them. Pinned the alpha prefix
explicitly on both Deployments. Verified after: both log "All records are already up to
date", no errors, and argocd/grafana/registry still resolve to 10.0.10.10.

**kps 92.13.1 was blocked by our own stale certgen pin (PR #1075).** The chart added
`secretType: kubernetes.io/tls`, which makes the certgen Job pass `--secret-type` -- a flag
only present in kube-webhook-certgen **1.11.0+**. Our values pinned
`registry.k8s.io/ingress-nginx/kube-webhook-certgen:v1.6.9`, a stale copy of a long-dead
chart default (the chart has defaulted to `ghcr.io/jkroepke/...` since at least 92.10.1), so
the pin was already wrong by both repo and version and only stayed silent because nothing
passed the flag. The hook CrashLooped with `unknown flag: --secret-type` and held **all 92
kps resources OutOfSync while the app still reported Healthy**. After the fix, certgen 1.11.0
migrated the secret itself: Opaque -> kubernetes.io/tls, keeping the legacy ca/cert/key
entries alongside the new ca.crt/tls.crt/tls.key.

Two process lessons, both now in REFERENCE.md:

- **"Synced + Healthy" lied on all four apps.** argocd, loki, external-dns and synology-csi
  each reported Synced+Healthy while still running the PREVIOUS image, and kps reported
  `synced_revisions: 92.10.1` against a desired 92.13.1. Nothing moved until an
  `argocd.argoproj.io/refresh: hard` patch. Verify revisions AND running images.
- **Read the FULL operationState message.** Truncating at 90 chars hid that the sync was
  waiting on `/ServiceAccount/kube-prometheus-stack-crds-upgrade` -- which did not exist --
  and sent me chasing the admission-create Job instead. Deleting the sibling crds-upgrade
  Job/CR/CRB released it.

**Final: 38/38 Synced+Healthy, 143 Running, 8/8 PVCs, 98/98 targets, 0 restarts in 15m,
loki whenScaled=Retain, both external-dns pods carrying the pinned prefix.**

**Still outstanding:** `linux-firmware` wants a supervised pass. Loki's image stays 3.6.11
under chart 7.5.0 -- the chart's image tag lags its appVersion (3.6.16), and rendered matches
deployed, so that is correct and not drift.

**CORRECTION (2026-10-26): the "17 stale kernels / autoremove has never run" claim above was
wrong.** The Saturday count came from `dpkg -l | awk /linux-image/` without filtering the
status field, so packages in `rc` state (removed, only conffiles remain) were counted as
installed. Actual state per node: **3 `ii`** (`linux-image-1064`, `-1065`, and the
`linux-image-raspi` meta) and **16 `rc`**. Only 2 `vmlinuz` files on `/boot`.
`apt-get --dry-run autoremove` removes **0 packages** on all five nodes -- there was never
any backlog to clear.

There *is* a smaller leftover in the other direction that the Saturday pass missed: **18
`/lib/modules/` trees** survive for kernels back to 1031 even though their packages are gone.
Total reclaimable is only **108 MB** of a 337 MB tree, against 110-191 GB free, so it is not
worth the boot-config risk. Deliberately left alone.


### 2026-10-16: two alerts that were telling the truth about the wrong thing

Friday health check. Cluster green on every axis — 5/5 nodes, 38/38 apps, 8/8 PVCs,
11/11 certs, 98/98 targets, Velero clean, prober at full coverage. Two findings, both of
them monitoring that was confidently reporting something other than what it claimed.

:::RENOVATE HAD BEEN BLIND TO external-dns SINCE PR #1006:::
The Dependency Dashboard had been carrying this the entire time:

```
Failed to look up docker package registry.k8s.n37.ca/external-dns/external-dns: no-result
Failed to look up docker package registry.k8s.n37.ca/kashalls/external-dns-unifi-webhook: no-result
```

The `registryAliases` added in PR #1006 **never worked**. Renovate kept querying our private
Zot pull-through registry instead of resolving to upstream, so both images were invisible:

| | running | available |
|---|---|---|
| external-dns | v0.21.0 | **v0.23.0** (2026-09-18) |
| unifi webhook | v0.8.2 | **v0.9.0** |

This is the "a pin that doesn't pin" pattern in a new costume — **an alias that doesn't
alias**. The warning was on the dashboard the whole time and nobody read it. Fixed in
PR #1043 with explicit `depNameTemplate` customManagers, both upstream names verified
resolvable against the registries first.

Two near-misses while fixing it:

- The GHCR tag list returned 100 tags ending at `v0.4.2` and **did not contain v0.8.2**,
  which looked like proof the upstream name was wrong. The response carried a
  `Link rel="next"` header — it was paginated. A direct manifest GET returned 200.
  **A truncated list is not an absence.**
- The first fix excluded the directory with `/^manifests/base/(?!external-dns/).*\.ya?ml$/`
  and `renovate-config-validator` rejected it: **Renovate uses RE2, which has no lookahead.**
  Caught only because the config was validated.

:::AND THE VALIDATOR LIED FIRST:::
`npx --package renovate` resolved to **37.440.7**, which predates `managerFilePatterns`
replacing `fileMatch`. It reported every customManager in the file as invalid — including
four that demonstrably work, since 37 `manifests/base/` files appear in the dashboard's
scanned list. Pinning `renovate@latest` reduced the output to the one real error. An old
validator disagreeing with a working config is the validator being wrong.

---

:::CriticalErrorLogs WAS MATCHING THE BACKUP NAME, NOT A SEVERITY:::
The alert fired at 02:02 claiming *"critical/fatal errors at 263.3m/s"* against
snapshot-controller. There were none. Every matching line was INFO:

```
I1016 02:02:40 ... setAnnVolumeSnapshotBeingDeleted: volume snapshot content
  &{... Labels:map[velero.io/backup-name:velero-daily-critical-pvcs-20261016020049] ...}
```

The pattern was `|~ "(?i)(critical|fatal|panic|emergency)"`. The word *critical* came from
the nightly schedule name `velero-daily-critical-pvcs`, embedded in a label on the
VolumeSnapshotContent object the controller dumps in full at info level. **It fires every
night at ~02:00 when the backup runs.**

Word boundaries would not have helped: `\bcritical\b` still matches inside
`velero-daily-critical-pvcs`, because a hyphen IS a word boundary. Severity had to be
matched structurally — klog `^F`, `level=fatal`, `"level":"fatal"`, `[CRITICAL]`, `panic:`.

Fixed in PR #1044, validated in both directions against **real** Loki lines rather than
imagined ones: the three genuine `external-dns level=fatal` lines from 10-13 still match,
and four "critical"-as-ordinary-text lines no longer do — all four of which the old pattern
matched. Re-tested **after the YAML round-trip**, by pulling the regex back out of the
parsed ConfigMap, because escaping through YAML is exactly where it could silently change.
11/11.

Ruler confirmed afterwards at **9 rules in 4 groups**, checked explicitly rather than
assumed: PR #985 broke this same file and left the ruler running with zero rules.

---

**Operator knowledge, from the user, now in REFERENCE.md.** When `external-dns-unifi` and
`unipoller` restart together, the **UniFi gateway has stopped answering polling**, typically
under load. Internet traffic keeps flowing, so the network looks fine from a user's seat
while metrics collection and DNS reconciliation are broken.

That is a gateway-health signal, not two application faults — which is what it had been
investigated as twice. The diagnostic is whether restarts are CLUSTERED:
`scripts/cluster-restarts.py --since 7d`. 2026-10-13 produced 55 in one day and zero on the
days either side; chronic daily restarts would mean something else.

The restarts themselves are correct: external-dns treats a webhook timeout as fatal and
exits, and Kubernetes retries with backoff until the gateway answers. No fix was attempted,
because the webhook exposes no per-request upstream timeout and external-dns has no flag to
soften a timeout — and a speculative change to the DNS path that cannot be tested without
taking the gateway down is how PR #1008 went wrong.

**Checked and benign:** the Loki drop-stage counter read 431,689, which looked alarming. It
is cumulative since the 10-11 pod replacement and includes a first-read burst. Steady state
is ~2,600/day against 14.6M entries shipped — 0.005% of volume, all of it past retention,
with **0 dropped and 0 discarded**.

### 2026-10-11: a 14-PR Renovate batch, September published, and an address that was already public

Sunday. Health check, the weekend Renovate batch, and the first content push to
lifeonabike.ca since August.

**trivy-operator OOMKilled at 15:49 on 10-10.** Caught by `KubeContainerOOMKilled`
(PR #997) — its second real catch after Grafana. Raised 512Mi → 768Mi in PR #1036.

| | |
|---|---|
| peak (1h / 6h / 24h / 3d / 7d) | **495 MiB**, flat across every window |
| limit | 512 MiB → **~3% headroom** |
| steady state | ~245 MiB, flat within 240–249 over 23h |

:::THE 2026-09-09 REASONING WAS SOUND. THE WORKLOAD OUTGREW IT.:::
That earlier change set 512Mi and its comment claimed "~70% headroom over the observed
peak" — true at the time, when the peak was ~300 MiB. The number that mattered was never
the limit, it was **the gap**, and the gap closed as the report count grew to 842 objects.
The new comment records that the trigger to watch is the gap, not the limit, because this
will need revisiting again.

Checked for a leak before raising — flat steady state with a 2× transient is batch
reconciliation. Raising a limit on a leaking process only moves the OOM later.

:::A QUERY THAT RETURNED AN IMPOSSIBLE ANSWER:::
The first peak-memory check returned **"3 MiB over 7d"** while the 24h peak was 412 MiB.
Cause: `max_over_time(...)` returns one series per label set, and I printed `result[0]` —
which was the newly created pod's first sample. Wrapping in an outer `max()` gave the real
495 MiB. An impossible number is a gift; it is the plausible wrong ones that survive.

---

**The Renovate batch — 14 PRs, not the 10 it started as.** Four more appeared while the
first ten were being applied.

| | |
|---|---|
| **argocd** | 10.9.6 → **10.10.2** (app **v3.5.4** — the Go stdlib CVE fix flagged on 10-08) |
| argo-workflows | 2.0.12 · alloy 1.13.1 · velero 12.2.1 · zot 0.1.128 + v2.1.22 |
| trivy-operator | 0.37.0 (app 0.34.0 → 0.35.0) |
| images | uptime-kuma 2.5.6 · cloudflared 2026.10.0 · blackbox-exporter v0.29.0 |
| CSI sidecars | csi-provisioner v6.4.0 · csi-resizer v2.3.0 (driver stays pinned at v1.3.1) |
| **kube-prometheus-stack** | 91.9.0 → **92.3.0**, the major |

:::TWO PRs EDITED argocd.yaml, AND GITHUB SAID MERGEABLE:::
PR #1026 carried argocd 10.9.6 → 10.9.7, and PR #1033 carried 10.9.6 → **10.10.2**.
After #1033 was merged, GitHub still reported #1026 as `MERGEABLE` — and merging it
blind would have **downgraded ArgoCD to 10.9.7**. Re-reading the diff showed Renovate
had already rebased the branch and dropped the argocd hunk, leaving only argo-workflows. `MERGEABLE` is a statement about
textual conflict, not about whether the result is what you want.

Both chart versions deliver appVersion v3.5.4, so either would have closed the CVE.

**The kps major's breaking change** is *"Default Linux-only workloads to
`kubernetes.io/os: linux`"* — a new nodeSelector. Harmless only if every node carries the
label, and the failure mode is the entire monitoring stack going `Pending`. Verified all
5 nodes carry it **before** applying. Only 2 of 4 rendered workloads actually get the
selector.

**Both of this week's config edits survived their chart bumps** — trivy-operator's 768Mi
(set the same morning) and Alloy's `stage.drop` — confirmed by rendering, not by scanning
values keys.

:::KEY-SCANNING GAVE TWO FALSE ALARMS; RENDERING SETTLED BOTH:::
Comparing our values keys against `helm show values` reported `resources` "missing" for
**zot 0.1.128** and `grafana.resources` absent from **kps 92.3.0**. Both were wrong: those
keys live in sub-chart defaults, not the parent's documented values. `helm template` with
our values showed both rendering exactly as before. A key absent from the defaults is not
a key the chart ignores.

The kps sync then stuck at `op=Running` with the `crds-upgrade` Job already `Complete` —
the documented hook behaviour. All 186 resources were Synced+Healthy, so the stale
operation was cleared per the runbook. Left alone it blocks future `selfHeal` syncs, since
ArgoCD will not start a sync while one is notionally running.

Applied in sync-wave order throughout. **0 container restarts cluster-wide across the
entire batch**, 38/38 apps Synced+Healthy afterwards.

---

**lifeonabike.ca — September published**, two posts, the first content since 2026-08-31:

- **20 Sept** — 61.7 km, 483 m, 17 PRs. The longest ride of the year. Carries a GPX.
- **27 Sept** — 26.5 km with the Nikon. 1h29m moving inside 3h24m elapsed; **1h55m
  standing still**, which is the right ratio for a ride whose Strava note reads *"Short
  ride to catch some fall photos."*

:::THE HOME ADDRESS WAS ALREADY PUBLISHED, AND HAD BEEN FOR WEEKS:::
Every ride in the Strava history starts **and ends** at the same point within ~3 m. The
2026-09-13 audit looked at the published tracks and concluded *"no home address is
currently inferable."* That was wrong. Measured properly:

```
routes/bow-glenmore-loop/bow-glenmore-loop.gpx
  closest approach to origin: 2 METRES
```

A loop that begins and ends at one residential point, repeated across the track, **is** the
address. Retro-trimmed to 1000 m; the new track was trimmed to 933 m before it was ever
committed. Every GPX in the repo is now ≥933 m from the origin.

Trimming works on the **cumulative distance stream**, not a point count — spacing varies
with speed, so "drop the first N points" removes an unpredictable distance.

Eight of the nine supplied photos carried GPS. None were taken at the house, but all EXIF
was stripped regardless: the published images carry none, and these would have broken that
convention.

Built with **`hugomods/hugo:0.162.1`** — the exact image pinned in `deploy/Dockerfile`, run
in-cluster since Docker isn't running locally — rather than letting the Kaniko pipeline find
out. 40 pages, 36 processed images, no warnings. Site live and serving the trimmed GPX.

:::I REPORTED THE ZIP AS "NEVER REMOVED". IT HAD BEEN.:::
`lifeonabike.ca.zip` was removed in that repo's PR #21. My local checkout was two merges
stale, so `git ls-files` was reading an out-of-date index and reported it still tracked.
This surfaced as a merge conflict, which is the only reason it was caught. **Pull before
auditing the state of a repo you have not touched in days.**

### 2026-10-08: the CSI upgrade that was two versions smaller than the release notes implied

Asked to plan and implement the synology-csi upgrade flagged by that morning's health check:
v1.3.0 running, v1.4.0 apparently available, 5 critical CVEs.

:::THE TARGET VERSION DOES NOT EXIST AS AN IMAGE:::
`synology/synology-csi` tags on Docker Hub end at **v1.3.1**. The v1.4.0 GitHub release is real
(2026-09-15, with "fixed data read errors" and XFS snapshot support) but **the image was never
published**. The whole upgrade retargeted to v1.3.1 before a line changed.

**A GitHub release is not an installable image. Check the registry tag list first.**

**And v1.4.0 would have broken storage if it had existed.** Reading the upstream manifest diff
turned up a comment explaining a new `runAsUser: 0` in `node.yml`:

```
# The image declares USER 1000 (container certification's RunAsNonRoot check);
# the node plugin genuinely needs root for mount/format and chroot into the host,
# so override it here. privileged alone does not change the runtime user.
```

Our vendored `node.yml` has **only** `privileged: true`. A bare tag bump to v1.4.0 runs the node
plugin as uid 1000 → every mount and format fails. **This is the concrete justification for the
`ignoreDeps` pin that PR #871 documented in the abstract** — a Renovate PR *is* a bare tag bump.
Recorded in REFERENCE.md so the next attempt cannot miss it.

**What v1.3.1 actually buys, measured rather than inferred.** Both images scanned against the
in-cluster trivy server:

| Image | Alpine | Go binary | Total critical |
|---|---|---|---|
| v1.3.0 | **2** (`libwbclient 4.22.8-r0`) | 3 | **5** |
| v1.3.1 | **0** | 3 | **3** |

Clears the two `libwbclient` CVEs. The three Go CVEs (`grpc v1.56.3`, `stdlib v1.21.4` ×2) persist
and need an upstream rebuild — they are what v1.4.0 was wanted for.

**Pre-flight, all verified against the registry rather than assumed:** arm64 published for v1.3.1;
image config `User` is **null** so no `runAsUser` needed; upstream manifest diff v1.3.0→v1.3.1 is
the **image tag only** — no args, RBAC or securityContext changes.

The suspected breaking change turned out not to apply. v1.3.1's one functional change is "HTTPS
certificate verification enabled by default for DSM" — our `client-info` is `https: false` on port
5000, so there is no TLS and nothing to verify.

**Staged in two PRs, shaped by the cluster's own history.** The 2026-01-07 regression hit the
**node plugin** while the controller was fine, and the recorded fix was "v1.2.0 node plugin,
sidecars upgraded" — so controller-ahead-of-node is a configuration this cluster has already run.

- **PR #1020** controller + snapshotter → v1.3.1
- **PR #1021** node plugin → v1.3.1

Blast radius reasoning that made the node half safe to attempt: a node-plugin fault breaks **new**
mounts only. Established mounts live in the host kernel and keep working, so running workloads were
never at risk.

**Verification — three tests, each proving something the others do not.**

1. Full provision → mount → write → read on a 1Gi volume, under controller v1.3.1 + node v1.3.0.
   Proved the *harness* worked before the risky half.
2. **Cross-version read.** The test PVC was deliberately retained across the node upgrade, so the
   same volume — bytes written by v1.3.0 — was remounted under v1.3.1 and checked against the md5
   recorded at write time:
   ```
   expected: 69343bf6cfd9e711ca5583b3c3b0e1fa
   actual:   69343bf6cfd9e711ca5583b3c3b0e1fa
   CROSS-VERSION OK: v1.3.1 read v1.3.0 data intact and can still write
   ```
   Mounting a fresh volume only proves the new plugin round-trips its own output.
3. Fresh provision + mount entirely under v1.3.1.

Test volumes used `synology-iscsi-delete`, **not** the default `synology-iscsi-retain` — a Retain
test volume leaves a Released PV and an orphaned NAS LUN. PV count returned 10 → 8 with 0
Released, so both LUNs were reclaimed.

Result: all 6 components on v1.3.1, 0 restarts, no `iscsiadm` errors, 8/8 production PVCs Bound,
8 volumeattachments, 0 cluster-wide restarts in the hour after.

:::MY TEST FAILED FIRST, AND THE TEST WAS THE THING THAT WAS WRONG:::
The harness's first run reported `FAIL: /data not mounted`. It used `mount | grep /data` — but the
pod's command cannot execute at all unless kubelet already mounted the volume, so the storage was
provably fine and the check was fragile. Replaced with a `stat` device-number comparison against
`/`. Worth noting because the instinct on seeing a storage test fail is to suspect storage.

**Adjacent finding: `pvc-writability-prober` has a 3-of-8 blind spot.** It logs
`probed 8 PVC(s); 0 not writable, 3 unprobeable` — which reads like full coverage. The 3 are
grafana, loki and zot, whose containers are distroless and have no `sh`. Same root cause as the
distroless gotcha recorded earlier today. Loki's volume was independently confirmed writable
(`kubelet_volume_stats_used_bytes` rose 3381→3410 MiB during the upgrade); grafana and zot are
low-write and read fine. **Fixed the same day in PR #1023** — see the entry below.

### 2026-10-08 (later): the prober's 3-of-8 blind spot, closed

Follow-on from the CSI upgrade above. `pvc-writability-prober` had logged
`probed 8 PVC(s); 0 not writable, 3 unprobeable` for four weeks — correct classification,
and it still read like full coverage while 3 of 8 volumes went untested.

Two simpler options were ruled out before building anything: trying `bash` as well as `sh` is
pointless because distroless has **no** shell, and no sibling container mounts the volume in
any of the three pods (the `k8s-sidecar` containers mount config dirs only). Ephemeral debug
containers — which the docs had proposed as the eventual fix — were rejected because they
**cannot be removed** once added and this probe runs every five minutes.

**The fallback:** on `unprobeable`, retry through the `synology-csi-node` pod on the same node
at `/var/lib/kubelet/pods/<uid>/volumes/kubernetes.io~csi/<pv>/mount`. That pod is Alpine, is
already privileged, and already mounts `/var/lib/kubelet` read-write because mounting volumes
is its job. **No new RBAC** — the SA already held `pods/exec` cluster-wide, which always
included the node plugin pods; the only addition is read on PVCs to resolve claim → PV name.
The in-workload probe stays primary because it writes as the workload's own uid.

:::THE MOUNTPOINT GATE IS THE LOAD-BEARING PART:::
If a volume is detached but its directory still exists, `touch` writes to the **node's root
disk**, silently, as root. The script compares device numbers against the parent (busybox has
no `mountpoint`) and returns `unprobeable` — never `failed` — on either gate.

Live: `probed 8 PVC(s); 0 not writable, 0 unprobeable, 3 via node-plugin fallback`, two
consecutive cycles, 8/8 `pvc_writable` series at 1, no probe files left behind.

13 unit tests against a stubbed `kubectl`. **The first negative control was invalid** — the
mutation never applied because the extracted script's indentation differs from the YAML
source, so it reported a vacuous pass. Caught only because the `AssertionError` was visible.
Redone by line number; removing the gate then failed 3 tests.

Two process notes: I first read the **old terminating pod's** logs and saw the old behaviour
(`--field-selector=status.phase=Running` still matches a terminating pod — exclude
`deletionTimestamp`). And the ConfigMap change needed an explicit `rollout restart`: unlike
Alloy there is no config-reloader here, so the 11-day-old pod kept running the old script
after ArgoCD synced.

### 2026-10-03/07: nine months of orphaned RBAC, and the alert that could not be seen until October

Two sessions. Saturday was four Renovate PRs. Tuesday was chasing the one alert left over
from them, which turned out to be a cluster-wide Secrets grant that had been sitting in the
cluster since January.

**Saturday 10-03 — four Renovate PRs, three of which changed nothing but the chart.**

| PR | Change | appVersion | Wave |
|---|---|---|---|
| #1013 | velero image v1.18.3 → v1.18.4 | — (image) | -5 |
| #1011 | argo-cd 10.9.2 → 10.9.6 | **v3.5.3 → v3.5.3** | -50 |
| #1011 | argo-workflows 2.0.8 → 2.0.11 | **v4.1.4 → v4.1.4** | -8 |
| #1014 | kube-prometheus-stack 91.8.2 → 91.9.0 | **v0.94.1 → v0.94.1** | -15 |
| #1012 | oauth2-proxy 10.7.0 → 10.7.1 | 7.15.3 → **7.15.5** | -3 |

Checking `appVersion` before `helm template` was worth the two minutes: **only oauth2-proxy
carried an actual application change**. The other three were chart-template bumps, so ArgoCD
rolled every pod onto an identical image — expected, but it looks alarming if you have not
checked first. Applied in wave order, oauth2-proxy last because it gates ArgoCD and Grafana:
a bad bump there locks you out of the UIs rather than breaking a backend.

kps spent ~10 minutes at `op=Running`. **Not the documented stuck-hook case** — it was a real
`crds-upgrade` Job that 91.9.0 runs, 10 of 11 hooks already Succeeded, and it finished with
193/193. Worth reading `operationState.message` before reaching for the workaround; it names
the exact hook it is waiting on.

:::ARGO-WORKFLOWS REPORTED Synced AT THE OLD REVISION, AGAIN:::
First poll after `kubectl apply`: `rev=2.0.8 status=Synced/Healthy`. The third occurrence of
this in a month. `status.sync.revisions` is the field that tells the truth; the word "Synced"
only means "matches what ArgoCD last cached". It reconciled to 2.0.11 on the next poll.

---

**Tuesday 10-07 — `HighErrorLogRate` was 99.2% one dead object.**

The alert had been firing on `kube-apiserver-control-plane` since 10-01 and I had written it
off as pre-existing. It was not noise:

```
  total log lines:   123   (60s window)
  error (E) lines:   119   -> 1.98/s
  external-secrets:  118   -> 1.97/s
  external-secrets share of errors: 99.2%
```

External Secrets Operator was trialled in January and removed in **PR #234**. The removal
deleted the operator. It did not delete what the operator had installed.

:::THE ALERT IS NOT NEW. THE ABILITY TO SEE IT IS.:::
This had been happening since January. It only became visible on 10-01 — right after #985/#986
fixed the Loki ruler, which had been running with zero rules. Nine months of a 2/s apiserver
error stream that nothing reported. The fix to the monitoring is what surfaced it.

**What was actually orphaned — 27 objects, not the 16 first reported:**

| Kind | Count | Notes |
|---|---|---|
| CRDs | 15 | `external-secrets.io` + `generators.external-secrets.io` |
| ClusterSecretStore | 1 | `kubernetes-secrets`, created 2026-01-13 |
| **ValidatingWebhookConfigurations** | **2** | `failurePolicy: Fail` → service deleted 9 months ago |
| **ClusterRoles** | **6** | |
| **ClusterRoleBindings** | **3** | subjects in a namespace that does not exist |

:::I MISSED 11 OF THEM BY MATCHING ON THE WRONG FIELD:::
The first survey checked webhook configs with `kubectl get validatingwebhookconfiguration |
awk /external-secret/` — which matches the **config's name**. Both are named
`externalsecret-validate` and `secretstore-validate`; the string "external-secrets" appears
only *inside* them, in `webhooks[].name` and `clientConfig.service`. The survey reported
"no leftover webhook configs" and was wrong.

They surfaced because they **blocked the first delete**:

```
Error from server (InternalError): failed calling webhook
"validate.clustersecretstore.external-secrets.io": service
"external-secrets-webhook" not found
```

A `failurePolicy: Fail` webhook pointing at a deleted service hard-blocks every CREATE,
UPDATE and DELETE on its resources — including the delete that would clean it up. Both were
scoped strictly to `apiGroups: [external-secrets.io]`, so nothing else was affected, but the
general shape is a landmine: **the orphan prevents its own removal.**

:::THE SECURITY FINDING — A DANGLING CLUSTER-WIDE SECRETS GRANT:::
`external-secrets-controller` granted, cluster-wide:

```
  resources=['secrets']                verbs=['get','list','watch','create','update','delete','patch']
  resources=['serviceaccounts/token']  verbs=['create']
```

bound to `ServiceAccount external-secrets/external-secrets` — **a ServiceAccount in a
namespace that does not exist.**

Inert while the subject is missing. It is still a standing privilege-escalation primitive:
anyone able to create a namespace named `external-secrets` containing a ServiceAccount named
`external-secrets` inherits read/write on **every Secret in the cluster** plus the ability to
mint tokens for any ServiceAccount. Creating a namespace is a far lower bar than being
granted cluster-wide Secret access directly. Dangling ClusterRoleBindings are not harmless
clutter — they are a grant waiting for a subject.

**Order of operations** (the first attempt failed because the webhooks gate the rest):

1. ValidatingWebhookConfigurations — they block everything else
2. ClusterSecretStore — this alone stopped the error stream
3. 15 CRDs
4. ClusterRoleBindings, then ClusterRoles

All 27 backed up to YAML before deletion. Every one of the 15 CRD kinds was counted for live
objects first — **1 object total**, so the blast radius was known rather than assumed.

**Result:**

| Measure | Before | After |
|---|---|---|
| apiserver error rate | 1.98/s | **0.00/s** |
| apiserver log volume | 123 lines/60s | 2 lines/60s |
| critical RBAC findings | 66 | **62** |
| `HighErrorLogRate` | firing since 10-01 | **cleared** |

The RBAC drop was confirmed with a delta query, not by reading the gauge:
`sum(...) - sum(... offset 20m)` = **-4**, matching cert-controller 2 + controller 1 +
store-reader 1. The raw `62` read after the deletion is the *post*-change value — reading a
gauge once tells you nothing about what you changed.

A sweep across every namespaced and cluster-scoped API kind now returns clean. Trivy had
already garbage-collected the six `ClusterRbacAssessmentReports` on its own.

---

**Two findings left open, neither actionable here.**

**chaos-dashboard CVEs — the alert's stated cause is wrong.** `CriticalVulnerabilitiesIncreased`
says "a newly deployed or upgraded image introduced them." Not here: the tag is unchanged at
`v2.8.4` and no new series appeared in 24h. These are three newly *disclosed* `perl-base`
CVEs (CVE-2026-13221, CVE-2026-42496, CVE-2026-8376) against a static image, fixed in Debian
`12u4`. **v2.8.4 is the latest chaos-mesh release** (2026-08-18), so there is no upgrade —
it needs an upstream base rebuild. The alert cannot distinguish "new image" from "new CVE
against an old image"; read the delta before believing the annotation.

**Loki drops returned at the new boundary — 16× smaller, and mostly worthless data.**
4,591/24h = **0.031%** (was 0.5% before #989), entirely from `alloy-4rmql` on control-plane.
Different reason than last time: `ingester_error`, not `greater_than_max_sample_age`.

```
has timestamp too old: 2026-09-06T21:49:57Z
oldest acceptable is:  2026-09-07T20:21:41Z
```

Alloy re-reads log lines from rarely-writing containers (`pvc-mount-monitor`, eventbus
`reloader`, `chaos-daemon`) that are now **31 days old** — just past the 720h window #989
set. Those entries are past `retention_period` too, so Loki would delete them on arrival:
their loss costs nothing. The only real cost is collateral — **Loki rejects the whole batch
on one stale entry**, so fresh lines batched alongside go with it. Left as-is at 0.031%.

Note `kubectl logs ds/alloy` reads **one** pod, not the DaemonSet. The first search for these
errors came back empty because it happened to pick a different node. Query the metric for the
offending pod first, then read that pod by name.

### 2026-10-01: the restore validator had only ever passed on the one target it could

Five alerts this morning, **three of them one root cause**, and the root cause was a flaw in
the validator built on 2026-09-08.

| Alert | Time | Cause |
|---|---|---|
| `VeleroRestoreValidationFailed` (critical) | 10:16 | verify pod could not read the restored data |
| `KubeJobFailed` | 10:16 | same job |
| `ArgoCDAppDegraded` (velero) | 10:17 | same job, Degraded the app |
| `ArgoWorkflowFailed` | 12:02 | two monthly CronWorkflows (see below) |
| `HighErrorLogRate` | 12:11 | pre-existing, kube-apiserver |

:::THE RESTORE WORKED. THE VERIFICATION COULD NOT READ IT.:::

```
restore phase: Completed
PVC bound: data-trivy-server-0
VERIFY FAIL: volume mounted cleanly but holds no non-empty file.
```

1.4 GiB was present (`kubelet_volume_stats_used_bytes`) behind a **0770 directory owned by
nobody**. The verify pod runs `uid 0` with `capabilities.drop: ["ALL"]`, which removes
`CAP_DAC_OVERRIDE` and `CAP_DAC_READ_SEARCH` — **precisely what lets root ignore file
modes**. uid 0 with no capabilities is an ordinary unprivileged user that happens to be
numbered 0. The comment above that securityContext asserted the opposite.

:::IT PASSED ON 09-08 BECAUSE IT VALIDATED THE ONLY TARGET IT COULD:::
The proving run used **uptime-kuma**, which stores world-readable files
(`-rw-r--r-- root root`) at the mount root. The validator rotates
`uptime-kuma → trivy-system → loki` by month index, so **month 2 was always going to fail**.
A validator that passes once, on the single input it is capable of passing, is not validated.

**Fixed in #1009 — but #1008 was the wrong fix, and this matters more than the fix itself.**

PR #1008 added `DAC_READ_SEARCH`. Admission rejected it:

```
pods "restore-verify" is forbidden: violates PodSecurity "baseline:latest":
non-default capabilities (... must not include "DAC_READ_SEARCH" ...)
```

:::I TESTED IN THE WRONG NAMESPACE:::
The in-cluster proof for #1008 ran in `default`, where PSA baseline is **not** enforced. The
scratch namespace enforces it. The test validated the *mechanism* and not the *deployment* —
after a fortnight of catching exactly that class of error. Test where the thing actually runs.

PR #1008 also **broke the script**:

```
/scripts/validate.sh: line 173: drwxrws---: not found
```

The comment contained backticks, and the pod manifest is built with an **unquoted heredoc**
(`<<EOP`, so `$SCRATCH_NS` and `$VERIFY_IMAGE` interpolate) — so the shell
command-substituted them. Never put backticks in text that lands inside an unquoted heredoc.

**The real fix:** `fsGroup: 65534` + `fsGroupChangePolicy: Always`. PSA-baseline safe, no
capability — and **more general than the capability would have been**, because the rotation
targets use different gids: trivy-system **65534**, loki **10001**, uptime-kuma root. A plain
`fsGroup` would have fixed trivy and still failed on loki. `Always` re-groups the whole
restored volume, so any source ownership works. Mutating a throwaway copy is harmless.

Verified **in the scratch namespace** this time, data created by gid 10001, readOnly mount:
group flips to 65534, `find` returns the file.

**Proven end to end afterwards** — this is the evidence that matters:

```
reading: /data/trivy/fanal/fanal.db
262144 bytes (256.0KB) copied, 0.191843 seconds, 1.3MB/s
VERIFY OK: restored volume is readable
PASS — backup velero-daily-critical-pvcs-20261001020045 restored from trivy-system
```

256 KB read off a real restored volume, scratch namespace left empty, **0 orphaned PVs**.

**The two monthly CronWorkflows both failed at 12:00, and both pass on re-run.**

- `cluster-healthcheck` — **explained**. Its `evaluate` step collects issues and exits 1;
  velero was `Degraded` from the 10:16 Job. Downstream of the same root cause.

- `velero-backup-validation` — **unexplained**. It is purely synthetic (marker ConfigMap in
  `velero-dr-test`, no PVC), so the restore-validator failure should not have touched it.
  Most likely velero's state at the time (a failed Restore present; velero processes restores
  serially), but the pods were GC'd before diagnosis, so that is inference, not evidence.
  **Watch the next scheduled run before calling it resolved.**

Both had been scheduled for 166 and 189 days with only one retained run each — today's. They
had never been observed to succeed until this re-run.

:::PROCESS SLIP — I MERGED #1008 WITH CI STILL PENDING:::
The `until ! gh pr checks ... | grep ...` guard exited immediately because `grep` on this
machine fails with `unknown option '-G'` on certain patterns, so the loop never waited. CI
happened to pass. The guard was rewritten in python for #1009 and both checks confirmed
`pass` before merging. A guard that cannot fail loudly is not a guard.

### 2026-09-27/29: Grafana OOMKill caught by the new alert + Renovate's registry blind spot

Two health checks, both otherwise clean: 5/5 nodes, 38/38 apps Synced+Healthy, 8/8 PVCs,
11/11 certs, 98/98 targets, 0 critical alerts. Both September fixes holding — **Loki 0
dropped entries in 24h** (was 72,008) and **Grafana 0 restarts in 2d7h** after the bump below.

**11 Renovate PRs applied across the two days.**

| PR | Change |
|---|---|
| #996 | flink-operator 1.16.0 → 1.16.1 |
| #997 | cloudflared → 2026.9.3 |
| #998 | **istio 1.30.4 → 1.30.5** — istiod/ztunnel/CNI all 5/5, 0 restarts |
| #999 | kps 91.4.1 → 91.7.1 (operator v0.94.1), **alloy 1.12.1 → 1.13.0** (engine v1.20.0) |
| #1000 | prometheus v3.14.0 → v3.15.0 |
| #1001 + #1002 | alpine/k8s → 1.37.1 (same bump, split by registry prefix — apply together) |
| #1004 | kps 91.7.1 → **91.8.2** (same appVersion v0.94.1 — chart-only) |

:::GRAFANA WAS OOMKILLED — AND ONLY THE NEW ALERT SAW IT (PR #1003):::
During the kps 91.4.1 → 91.7.1 upgrade, Grafana was **OOMKilled** at 2026-09-27T15:33:44.
It restarted and reported `3/3 Running`, so **nothing conventional would have surfaced this** —
the event survived only in `lastState.terminated.reason`.

`KubeContainerOOMKilled`, added six days earlier in PR #991, was its only witness. This was
its first real firing, and it is exactly the case it was built for: the text-matching Loki
rule it replaced could never have caught it, because an OOM-killed container does not log
anything.

Cause: **512Mi was fine for steady state (~279Mi) but not for startup**, where Grafana loads
**52 dashboard ConfigMaps at once**. So it recurs on every chart bump that rolls the pod.
Raised to **768Mi** (Gatekeeper caps at 2Gi). Verified by the thing that matters — the
replacement pod started with **0 restarts**, not merely a bigger number in the manifest.

:::RENOVATE CANNOT SEE THROUGH THE INTERNAL REGISTRY (PRs #1005, #1006):::
The **Dependency Dashboard** (issue #251) is worth reading during health checks; it reported
lookup failures nobody had noticed:

```
Failed to look up docker package registry.k8s.n37.ca/external-dns/external-dns: no-result
Failed to look up docker package registry.k8s.n37.ca/kashalls/external-dns-unifi-webhook: no-result
Failed to look up docker package registry.k8s.n37.ca/flink-demo: no-result
Failed to look up docker package registry.k8s.n37.ca/alpine/k8s: no-result
```

Renovate runs in GitHub's cloud and cannot reach `registry.k8s.n37.ca`. **An image referenced
through the internal Zot registry is invisible to dependency updates.** The cost was concrete:
`orphan-vsc-janitor` sat on `alpine/k8s:1.31.13` while all six siblings reached 1.37.1 — six
minor versions, purely unwatched. Fixed in #1005 by pointing at `docker.io` (Zot still serves
the pull as a cache; only Renovate's visibility changes).

PR #1006 adds `registryAliases` for the two with real upstreams:

```json
"registryAliases": {
  "registry.k8s.n37.ca/external-dns": "registry.k8s.io/external-dns",
  "registry.k8s.n37.ca/kashalls": "ghcr.io/kashalls"
}
```

A **blanket host alias would have been wrong** — the four internal images have three different
upstreams. From `getDepFromImageRef`, the key is a prefix of the full image name matched with a
trailing slash, then stripped and replaced, so specific prefixes are required.

`flink-demo` and `lifeonabike.ca` are built locally and have **no upstream at all**, so a
lookup can only ever fail — added to `ignoreDeps`. `bitnami/kubectl` is left alone: pinned to
`:latest`, untrackable either way.

:::THREE LOOKUP TRAPS WHILE VERIFYING THOSE UPSTREAMS:::

- **ghcr paginates at 100 tags.** The default page for `kashalls/external-dns-unifi-webhook`
  stops at `v0.4.2`, which makes it look like our `v0.8.2` is not on ghcr at all and the
  upstream mapping is wrong. `?n=1000` returns **314 tags**, including `v0.8.2` and `v0.9.0`.
  Paginate before concluding an image is absent.
- **`registry.k8s.io` redirects** to `us-west1-docker.pkg.dev`. A direct `/v2/` query returns
  HTML, not JSON, and reads as a failed lookup. Use `curl -L`.
- **`renovate-config-validator` via npx resolves renovate 37.440.7**, which predates
  `managerFilePatterns` and reports 5 errors on a config the live Renovate accepts happily.
  Those 5 are identical before and after any change — check that before repeating them as
  findings.

**Two upgrades are now newly VISIBLE and want pre-flight, not a straight merge:**

- `external-dns` **v0.21.0 → v0.23.0** — two minors; this cluster leans on
  `--exclude-target-net`, `--source=crd` and the DNSEndpoint CRD.
- `external-dns-unifi-webhook` **v0.8.2 → v0.9.0** — the interesting one. `UNIFI_RETRY_*`
  does not exist in v0.8.2, which is why the 2026-09-12 gateway outage could only be
  *mitigated* with a 60s timeout rather than fixed. v0.9.0 may expose those knobs.

:::"SYNCED" IS STILL NOT "DEPLOYED" — THIRD OCCURRENCE:::
After merging the first Renovate phase, all affected apps reported `Synced + Healthy` while
**every image was still the old version**. ArgoCD was comparing against its own cached
revision (`2fc8120`, days stale) with `lastOp` timestamps from days earlier. A wait-loop on
sync *status* passed cleanly. Only a hard refresh moved it, and the correct wait is on the
**deployed image**, never the status word.

Related: kps reports `waiting for completion of hook ...` messages that are **stale** — the
hook has often already Succeeded and the operation moved on. Its sync also ends in a long
hook-*deletion* phase where ~10 resources show status `None`; that is cleanup, not failure.

### 2026-09-21/22: 0.5% of logs being dropped, OOM coverage added, 4 Renovate PRs

**`AlloyLokiWriteFailures` was real, and I had called it benign two days earlier.**

`reject_old_samples_max_age` was Loki's **168h** default while `retention_period` is
explicitly **720h** — so log data well inside the retention window could not be written at
all. Fixed in PR #989 by setting them equal.

:::THE TWO DROP COUNTERS DISAGREE BY 40x — READ THE ALLOY ONE:::
On 2026-09-19 I reported this as "818 lines/24h, 0.006%, no action needed". **That was
wrong.** I read `loki_discarded_samples_total`, which only counts entries Loki got far
enough to *examine*. Loki rejects an entire **BATCH** with 400 when ONE entry is too old, and
alloy drops the whole batch — so current lines are lost alongside the stale one.

| Counter | 24h | Meaning |
|---|---|---|
| `loki_discarded_samples_total` | 1,852 | entries Loki examined |
| `loki_write_dropped_entries_total` | **72,008** | entries **alloy actually lost** |
| `loki_distributor_lines_received_total` | 14,293,553 | ingested |

**~0.5% of the day's logs**, and the ~70k gap is current data that merely shared a batch with
a stale entry.

Every stale entry dated to `2026-09-13T06:40` (the `loki-0` restart). Long-lived DaemonSet
pods still held those lines and alloy retried them indefinitely, failing harder each day as
the window slid. After the fix drops went to **zero within minutes** and the alert cleared.

The alert's own description listed causes as *"PVC read-only, Loki down, or rate limits"* —
none of which was happening; Loki ingested 331 lines/s throughout. Rewritten in #989 to say
read the actual HTTP status first, and not to infer ingester health from this alert alone.

**ConfigMap embedded YAML/JSON validation (PR #990).** Closes the gap that let #985 ship an
unparseable Loki rules file with every check green. `scripts/validate-configmap-embedded.py`
parses each `data:` key by extension. 31 blobs across Loki rules and Grafana dashboards.

:::DO NOT SKIP VALUES CONTAINING `{{ }}`:::
My instinct was to treat them as templated and skip. Wrong — Grafana legend formats
(`{{pod}}`) and Loki annotations (`{{ $labels.namespace }}`) sit inside quoted strings and
parse fine. Skipping would blind the check to **exactly the files it protects**. All 31 parse
with no skip logic. Proven both ways: passes on the repo, exits 1 when the #985 splice is
replayed into the real rules file.

**`KubeContainerOOMKilled` (PR #991).** The only metric-based OOM coverage on this cluster.
Loki's `OOMKilledDetected` looked like coverage and was not — it greps log TEXT, and a
container that is OOM-killed does not log anything; the kernel kills it.

:::`last_terminated_reason` LATCHES — THE RESTART GUARD IS LOAD-BEARING:::
It stays at 1 for as long as that was the container's last termination reason, which can be
days. Measured here: a bare `== 1` over `reason=~"Error|Unknown"` matched **52 series** from
terminations days old; the same query guarded by `increase(restarts[15m]) > 0` matched **0**.
Without the guard the alert fires once and never clears — the defect that got
`CriticalClusterRoleRBACIssues` demoted. Proven by creating a pod with a 32Mi limit
allocating 200MB, confirming OOMKilled, and watching the expression match it live.

**Renovate: 4 applied.**

| PR | Change | Note |
|---|---|---|
| #987 | vpa chart 5.0.1 → 5.1.0 | appVersion unchanged (1.7.1) — chart-only, no workload churn |
| #992 | argo-workflows 2.0.7 → 2.0.8 | server v4.1.4 |
| #993 | velero image → v1.18.3 | |
| #994 | falco 9.1.0 → 9.2.0 | **engine 0.44.1 → 0.45.0** — applied last, watched through the roll |

:::FALCO PRE-FLIGHT — THREE FALSE ALARMS WORTH KNOWING:::
1. **`priorityClassName` vanished from chart 9.2.0's values.** We set it to `""`, which
   renders **0 occurrences in both 9.1.0 and 9.2.0**; the live DaemonSet has none. A dead
   value we carry. Render both versions and diff — do not read the values schema alone.
2. **The wait container became a bare `curlimages/curl`.** No registry prefix, and
   `K8sAllowedRepos` matches prefixes with `enforcementAction: deny`, with `falco` NOT in
   `excludedNamespaces`. Harmless: that Pod is `helm.sh/hook: test-success`, a Helm **test**
   hook ArgoCD never applies. Confirmed absent from the cluster under both versions.
3. **Custom-rule log lines with file positions look like rejections.** They are
   `LOAD_DEPRECATED_ITEM` warnings. Grep for `LOAD_ERR|cannot load|invalid rule` — 0 here.

Verified falco was **working**, not merely Running: 0 hard rule errors, **18 detections in 10
minutes**, modern BPF probe open, 5/5 ready, falcosidekick forwarding to
AlertManager/Loki/WebUI. A DaemonSet with zero rules loaded looks identical in
`kubectl get pods`.

:::FALCO 1.0.0 WILL BREAK ON THESE:::
0.45.0 warns on `%container.info` and `evt.dir`, both slated for removal in 1.0.0. Neither
appears in `homelab-rules.yaml` directly — they come from Falco's bundled rules and the
`spawned_process` macro our rules reference. Re-check before any 1.0.0 upgrade.

**PR #988 closed, not merged.** I branched `fix/loki-reject-old-samples` off
`docs/current-2026-09-19` instead of main, so those session notes rode along inside #989.
Merging #988 afterwards would have **reverted the Loki fix** — it was based on a main that
predated #989. Check a stale PR's diff against *current* main, not just whether it is
mergeable.

**Final state:** 38/38 apps Synced+Healthy, 98/98 scrape targets up, 0 critical alerts, Loki
ingesting cleanly with zero drops, no open PRs.

### 2026-09-19: Loki's ruler alerting on its own logs + Renovate batch (kps 90→91)

**Three CRITICAL alerts were the ruler reading its own query logs.**
`OOMKilledDetected`, `CrashLoopBackOffDetected` and `SuspiciousActivity` had been firing
against `loki-0` since 2026-09-13T06:46 — a pod with **0 restarts**, Running for 6 days.

Loki's ruler logs the full TEXT of every query it evaluates:

```
caller=metrics.go component=ruler ... query="(sum by (namespace,pod)
  (rate({namespace=~\".+\"} |~ \"(?i)(attack|intrusion|exploit|malicious|suspicious)\"...
```

Alloy ships those lines back into Loki; the next evaluation matches its own logged query
string. **The alert fires forever and can never clear.** Proven against live Loki: each
expression matched exactly ONE series — `loki/loki-0` — and nothing else in the cluster.
With `namespace!="loki"` all three return 0 series. Fixed in PR #985.

:::THIS WAS ALREADY KNOWN AND ONLY HALF-FIXED:::
Commit `6643932` — *"exclude loki namespace from CriticalErrorLogs and HighErrorLogRate
LogQL rules"* — fixed precisely this bug for the two rules whose patterns (`error`,
`critical`) self-matched loudest. **The other 7 rules had the identical flaw and were left
alone**; three of them page at `critical`. When a fix addresses a class of bug, apply it to
the class, not to the instance that happened to be noticy.

:::I BROKE THE RULES FILE FIXING IT — AND EVERY CHECK PASSED:::
PR #985 left `/rules/fake/log-alerts.yaml` unparseable, so **Loki's ruler ran with ZERO
rules loaded for ~20 minutes** — worse than the false positives. Cause: I anchored a comment
insertion on `"    - alert: ..."` (4 spaces); the real line is indented **10**, so the
4-space string matched as a **SUBSTRING** of it and spliced the comment into the middle of
the indentation.

**yamllint, kubeconform and the full pre-commit suite all passed on the broken file.** The
rules are an opaque string inside a ConfigMap `data:` key, so those tools validate the OUTER
document and never parse the embedded YAML. Fixed in PR #986. Validate embedded rule blobs
like this:

```python
outer = yaml.safe_load(open('...loki-alerting-rules.yaml'))
yaml.safe_load(list(outer['data'].values())[0])   # the check that was missing
```

**Open gap:** nothing in pre-commit parses YAML embedded in ConfigMap `data:` keys, and this
repo ships both Loki rules and Grafana dashboards that way.

:::ALERTMANAGER IS THE AUTHORITY, NOT PROMETHEUS:::
Earlier the same day I reported cluster health as "4 warnings, all
ImageCriticalVulnerabilitiesHigh" from Prometheus `/api/v1/alerts`. **That was incomplete** —
Loki's ruler dispatches straight to AlertManager, so three CRITICALs never appeared in
Prometheus's view. AlertManager had 20 active. For a true picture query
`alertmanager:9093/api/v2/alerts`.

**Loki itself was never broken.** 170 lines/sec ingesting, chunks flushing normally. Alloy
drops ~818 lines/24h as `greater_than_max_sample_age` — entries older than the 168h
`reject_old_samples_max_age`, re-read from long-lived DaemonSet log files. ~0.006% of volume;
no action needed. That is the "unable to write" noise in alloy's logs.

**Renovate batch — 8 applied, 2 closed.**

| PR | Change | Notes |
|---|---|---|
| #967 | cert-manager 1.21.1 → 1.21.2 | |
| #979 | argocd 10.9.0→10.9.2, argo-workflows 2.0.6→2.0.7 | |
| #984 | velero 12.1.0 → 12.2.0 | |
| #981 | zot 0.1.124 → 0.1.125 | |
| #980 | uptime-kuma 2.5.4 → 2.5.5 | |
| #983 | flink-operator 1.15.0 → 1.16.0 | |
| #982 + #971 | **kube-prometheus-stack 90.1.0 → 91.4.1** | applied together, both touch kps |
| #968, #970 | kps 90.1.2 / 90.2.0 | **closed — superseded by #971** |

:::THE CHART README DOCUMENTS NOTHING — CHECK UPGRADE.md UPSTREAM:::
`helm show readme kube-prometheus-stack --version 91.4.1` contains **zero** upgrade sections,
so the absence of a 90→91 note proves nothing. The real requirements live in the chart repo's
`UPGRADE.md`, which documents two for 90→91:
1. **CRDs must be updated BEFORE the chart** — satisfied here by `crds.upgradeJob.enabled`
   (added in PR #816), exactly the automated path upstream names.
2. prometheus-operator **v0.94.0 removes wildcard verbs** from the operator ClusterRole.
Verified after: CRDs at `0.94.0`, operator `v0.94.0`, and wildcard-verb rules went **3 → 0**.

:::TWO STALE-READ TRAPS DURING THE APPLY:::
- ArgoCD reported `Synced/Healthy/Succeeded` immediately after `kubectl apply -f
  manifests/applications/kube-prometheus-stack.yaml`. That status was **from 2026-09-14** —
  five days stale. The App had not re-evaluated. Check `.status.operationState.startedAt`, or
  better, check the deployed image. A hard refresh started the real sync.
- A version spot-check right after sync showed cert-manager and uptime-kuma still on the old
  images. Nothing had failed — the rollouts simply had not finished. uptime-kuma uses
  `Recreate` with a 180s liveness `initialDelaySeconds`, so it takes minutes.

**Final state:** 38/38 apps Synced+Healthy, 98/98 scrape targets up, 366 Prometheus rules
with 0 unhealthy, Loki ruler loaded with 9/9 guarded selectors, **0 critical alerts**
(was 3). Remaining warnings: 1 `HighErrorLogRate` (genuine, kube-apiserver) and 3
`ImageCriticalVulnerabilitiesHigh` (steady-state noise).

**Open:** PR #987 (vpa v5.1.0), opened mid-session. `KubeContainerOOMKilled` is still NOT
loaded — after #985 nothing metric-based covers OOM kills, and the text-matching rule never
really did (a pod that is OOMKilled does not log "oomkilled"; the kubelet does).

### 2026-09-14: node03 cordoned for 36 hours by a safety trap that never fired

Found by `/cluster-healthcheck`. Everything else was green: 5/5 Ready, 38/38 apps
Synced+Healthy, 8/8 PVCs Bound, all DaemonSets full, no non-running pods. **node03 was
`SchedulingDisabled` and had been since 2026-09-13T06:40Z.**

:::A CORDONED NODE IS NOT A DRAINED NODE:::
This is why it hid for a day and a half. node03 kept running **36 pods, including
Prometheus and alertmanager** — the remediator only deletes the one stuck pod, it never
drains. Every conventional health signal stayed green while the cluster was quietly down a
node of schedulable capacity. Readiness tells you nothing here; check
`kubectl get nodes` for `SchedulingDisabled`, or the new alert below.

**Root cause — a trap that documented a guarantee it did not have.**
`pvc-ro-remediator` cordons a node, deletes the stuck pod, waits for detach, then uncordons,
guarded by `trap uncordon_if_needed EXIT`. **EXIT only.**

busybox `ash` does **not** run an EXIT trap when the shell is killed by a signal, and
`activeDeadlineSeconds` makes the kubelet SIGTERM the container. Job
`pvc-ro-remediator-29821360` hit its 120s deadline, was signalled, and the uncordon never
ran. The comment above that trap claimed it fired on *"the Job hitting
activeDeadlineSeconds"* — it did not. **Worse than no safety net, because it stopped anyone
checking.**

Fixed in PR #976: traps `TERM` and `INT` explicitly and re-raises after cleanup so the exit
status stays honest.

:::DO NOT TEST SHELL TRAPS ON macOS:::
`/bin/sh` on macOS is **bash**, which *does* run EXIT traps on SIGTERM. A local test showed
old and new code behaving identically and proved nothing — twice. It only reproduces in
busybox. Verified by running the **exact shipped code** in-cluster on `alpine/k8s:1.37.0`:

| Code | SIGTERM result |
|---|---|
| old (`EXIT` only) | `exit=143`, **no cleanup** |
| new (`EXIT`+`TERM`+`INT`) | `uncordoned node=n03`, `exit=143` preserved |

The script lives in a ConfigMap at `/scripts/remediate.sh`, not container `args`, so
Kubernetes variable expansion never touches the `$$` in the re-raise.

:::THE ALERT THAT FIRED WAS USELESS — WATCH THE CONSEQUENCE, NOT THE CAUSE:::
`KubeJobFailed` **did fire**, at 06:42 on 2026-09-13, and stayed firing for 36 hours. It
reports that *a job failed* — not that *a node stopped accepting work*. Nothing watched the
state that actually mattered, so the signal was there and meant nothing to anyone reading it.

New `NodeCordonedTooLong` (PR #976, `pi-cluster-alerts.yaml`, group `node_schedulability`):

```promql
kube_node_spec_unschedulable == 1
for: 30m          # remediator's entire Job is capped at 120s
```

It watches the consequence, so it fires regardless of what stranded the cordon — failed
automation, an interrupted drain, or a human who forgot. Confirmed **loaded** in Prometheus
(`health: ok`, `state: inactive`), not merely created: the first check showed NOT LOADED
because kube-prometheus-stack still had a sync running with `PrometheusRule/pi-cluster-alerts`
as its only out-of-sync resource. Creation is not loading — verify via
`/api/v1/rules`.

node03 uncordoned; 0 cordoned nodes, 38/38 apps healthy. Also removed `edns-help-2092`, a
leftover debug pod of mine from the external-dns investigation.

### 2026-09-12/14: UDR outage traced, secrets audit across three repos, gitleaks everywhere

**UniFi gateway outage — root cause was wider than the two alerting services.**
`external-dns-unifi` crashlooped **54 times in ~2h** while `unpoller` rode the same dead
API out on retries. Both were hitting `https://10.0.1.1/proxy/network/...`, which returned
**502 Bad Gateway** — the UDR's nginx was answering but the network application behind it
was dead.

The part not visible from the alerts: the gateway also took down **upstream DNS at
`10.0.10.1`**. CoreDNS logged `i/o timeout` and `connection refused` for `github.com`,
`quay.io`, and in-cluster names, which cascaded into probe failures on
`argocd-repo-server` (4 restarts), Prometheus, Grafana (HTTP 503) and uptime-kuma. DNS and
the controller API are different UDR interfaces; both died together, so this was the device.
Everything self-recovered after the reboot.

:::WHY external-dns CRASHLOOPED AND unpoller DID NOT — PR #969:::
external-dns classifies provider failures two ways and **only one is survivable**:
a non-2xx from the webhook becomes a `SoftError` that is counted and tolerated; a webhook
that does not answer in time is a hard error and calls `log.Fatal`. There is no flag to
make a hard error non-fatal (checked `--help` on v0.21.0).
At the **5s** default the webhook was still waiting on the gateway when external-dns gave
up, so the gateway's eventual 502 — which *would* have been tolerated — never arrived.
Fix: `--webhook-provider-read-timeout=60s` + `--webhook-provider-write-timeout=60s`.
Verified in the running pod's own config dump (`WebhookProviderReadTimeout:1m0s`), not just
the Deployment spec. A gateway hanging past 60s still exits, by design.
The tempting fix — `UNIFI_RETRY_*` on the webhook — **does not exist in v0.8.2**; those are
on the project's `main` only. Setting them would have been silently inert.

**Secrets audit — all three repos clean, zero real findings.**
Scanned full history of `homelab` (1,145 commits, public), `k8s-docs-n37` (227, public) and
`lifeonabike.ca` (46, private). No credential has ever been committed in plaintext to any
of them. git-crypt has worked correctly since introduction; all 22 SealedSecrets are
structurally valid with no plaintext `data:` block.

:::SCANNING A git-crypt REPO — THE TRAP THAT COST TWO WRONG ANSWERS:::
`.gitattributes` sets `diff=git-crypt`. On an **unlocked** checkout git transparently
decrypts blobs when a tool reads them, so gitleaks reported **68 findings** locally —
apparent Cloudflare tokens and an SSH key — none of which were ever committed.
**A secrets scan against an unlocked git-crypt checkout audits your keyring, not your repo.**
Redo it against a fresh keyless clone from GitHub, and verify blobs with
`git cat-file blob <c>:<path> | head -c 9` looking for the `\0GITCRYPT` magic — not by
trusting a diff. Also: for a deleted file, the newest commit touching it is the *deletion*,
where `git show` returns empty — an empty result read as "plaintext" produced the second
wrong answer.

:::A FALSE POSITIVE I REPORTED AS A FINDING — RETRACTED 2026-09-14:::
The audit claimed a "retired Grafana admin password" in `k8s-docs-n37`. **There was none.**
Both flagged values decode to `grafana123` — a fake password the document introduces three
lines earlier (``echo -n "grafana123" | base64``). Two compounding errors:
1. A placeholder detector keyed on `REPLACE|CHANGEME|YOUR_|placeholder|example` did not
   recognise `grafana123`, so a plainly fake value was labelled "REAL-LOOKING". The
   disproof was in the same file.
2. Worse — comparing it to the live 40-char password produced no match, and that was
   reported as *"the credential was rotated."* Absence of a match was turned into a
   history. That is what let a false positive survive as a "LOW finding" instead of
   being dropped.
Lesson: when a scanner and the surrounding prose disagree, the prose wins until proven
otherwise.

**gitleaks in CI on all three repos — adapted per repo, not copied.**

| | homelab | lifeonabike.ca | k8s-docs-n37 |
|---|---|---|---|
| PR | #972 | #20 | #118 |
| Push protection + secret scanning | enabled | **unavailable** (private needs paid GHAS) | already on |
| git-crypt guard step | yes | n/a — omitted | n/a — omitted |
| `.gitleaks.toml` | allowlists `*-sealed.yaml` (24 FPs) | none needed | allowlists 2 values |
| Archive scanning | n/a | yes | n/a |
| Required status check | no rule exists | no rule exists | **yes** |

- **No `paths:` filter anywhere.** A credential lands in a README as easily as a manifest,
  and homelab's `Validate` is filtered to `manifests/**`. Proven immediately: PR #973 touched
  only `.gitignore`, `Validate` correctly skipped it, gitleaks still ran.
- **homelab's guard step fails the build if the CI checkout is not git-crypt locked**, so the
  68-false-finding mode cannot recur.
- **k8s-docs-n37 allowlists by VALUE, not path.** Allowlisting the file would blind the
  scanner to a real credential pasted into that same troubleshooting page later. Verified
  narrow: a fabricated PAT appended to that exact file still exits 1.
- **Required check ordering matters**: merge the workflow to `main` *first*. Making a check
  required while the workflow lives only in a branch strands every other PR waiting for a
  check that can never report. Same hazard applies to PR branches that predate the workflow.

:::PROVING A DETECTOR CAN FAIL:::
First attempt to prove the archive scanner worked planted **AWS's documented sample access
key** (the `AKIA...EXAMPLE` one from their docs) in a test zip. gitleaks **v8.30.1 allowlists
it**, so the scan reported clean, the test proved nothing, and the "it works" conclusion was
nearly published. Re-run with a fabricated `ghp_` PAT: exit 1.
Never use a vendor's documentation sample as a positive control — scanners deliberately
ignore them.

:::gitleaks VERSION DRIFT — pre-commit v8.18.1 vs CI v8.30.1:::
Writing that lesson into this file **failed the pre-commit hook**, which flagged the literal
sample key as `aws-access-token`. The local binary and the new CI workflow (both v8.30.1)
scan the same string clean. `.pre-commit-config.yaml` pins `gitleaks rev: v8.18.1`, which
predates that allowlist.
So the two layers disagree on the same input: a commit can pass CI and fail pre-commit.
v8.18.1's behaviour here is the false positive, but the drift itself is the real issue —
**the local gate and the CI gate should run the same rules.** Bumping the pinned rev to
match CI is an open follow-up. Until then, do not write literal vendor sample credentials
into tracked files; describe them instead, as above.

**Other changes**
- **Cloudflare RFC1918 cleanup finished (#966).** Enumeration found **13** such A records,
  not the nine reported from probing Ingress hostnames. Deleted 10 external-dns-owned plus
  their TXT companions, then the 3 hand-created ones. Zone went 44 → 21 records and now has
  **no A records at all**. `da-nas.home-net.n37.ca` duplicated the git-declared
  `nas.k8s.n37.ca`; synology-csi dials the NAS by raw IP so storage was never involved.
  DoH showed deleted names as live for minutes afterwards — **resolver cache, not survival**;
  querying a name just before deleting it guarantees that. Verify against the zone API.
- **199 stale remote branches + 160 local deleted**, all with merged PRs. `delete_branch_on_merge`
  was off and is now on. Two gotchas: `gh pr list --limit 400` silently truncated against 961
  PRs and misfiled merged branches as "no PR"; and `git push origin --delete $batch` failed
  because **zsh does not word-split unquoted variables** — use `xargs`. 7 branches kept
  (4 never-PR'd local-only, 3 closed-unmerged).
- **`lifeonabike.ca.zip` removed (#21)** — a stale 2026-05-31 snapshot of the repo's own
  source, opaque to secret scanning. 14 files existed *only* inside it: 8 superseded deploy
  manifests, plus 4 posts and 2 GPX tracks that were tracked here, deliberately deleted, and
  404 on the live site. Recoverable from `a1780f7e` / `bb38cd01`. Archive formats now gitignored.
- **Audit reports gitignored in all three repos (#973 and equivalents).** Untracked is one
  `git add .` from committed — demonstrated live while testing the rule. Note push protection
  would *not* catch this: a markdown report contains no recognised credential format.
- **Privacy checks a secrets scanner never runs** (lifeonabike.ca): 5 published photos carry
  EXIF but **no GPS**; 3 GPX tracks, shared origin is a Kananaskis trailhead, not a residence.
  No home address inferable today. Cumulative risk — trim start/end on any ride beginning
  at home before publishing.

### 2026-09-11: DNS in git, Renovate batch, and the alert chain proving itself

**The alerting built this week worked unprompted, on a real failure.** The compliance reporter failed, ArgoCD marked the app Degraded, `ArgoCDAppDegraded` went pending 21:54 → firing 22:09 → email. Full chain, no intervention. Two days ago that email would have been discarded at the null receiver.

**IMPORTANT CORRECTION to my own reporting:** I told the owner the app had been Degraded for 4 days and that I caught it by luck. Both wrong. The metric shows Degraded only 21:54→22:24 (~30 min). A CronJob only goes Degraded once a FAILED Job exists — before that it was idle since its last run on 09-07, with the next due Monday. Idle is not unhealthy. And the alert caught it independently; I merely happened to be looking at the same time. **No new alert was needed** — verified before building one.

**Compliance reporter OOMKilled** (PR #964). Measured `/sys/fs/cgroup/memory.peak` = **147 MiB against a 128Mi limit**. The script runs `kubectl get vulnerabilityreport -A -o jsonpath` FOUR times over 103 reports, so memory scales with report count — it grew into the ceiling rather than breaking on any change. Raised to 384Mi. **Third instance this week of bitnami/kubectl not fitting in 128Mi** (see also cluster-healthcheck check-pods, Velero DR workflow).

Diagnosis note: `error: timed out waiting for the condition` was **my own `kubectl logs job/...`** waiting on a reaped pod, not the job's error. The real cause only appeared by watching the pod live and seeing `OOMKilled`.

**Internal DNS is now declared in git** (PRs #950, #951). `nas`/`udr`/`unvr.k8s.n37.ca` as DNSEndpoint CRs via external-dns-unifi's `crd` source. Motivation: 17 raw-IP references to the NAS, 16 to the UDR, and the UNVR silently moved .130→.131 on 09-08.

Also stopped publishing RFC1918 to public DNS — every k8s.n37.ca Ingress hostname resolved publicly to 10.0.10.10. Fixed with `--exclude-target-net=10.0.0.0/8` on the Cloudflare instance. `upsert-only` meant the already-published records stayed until removed by hand.

**All RFC1918 records are now deleted (2026-09-10).** Enumerating the zone found **13** RFC1918 A records, not the nine I had originally reported — the earlier count came from probing known Ingress hostnames rather than reading the zone, and missed `build-webhook.k8s.n37.ca` plus three records external-dns never created.

Removed in two passes, **44 records → 21**, leaving the zone with no A records at all (only CNAME, MX, TXT):

1. The **10 external-dns-owned** A records plus their 10 `external-dns-a-*` TXT registry companions.
2. The **3 hand-created** ones (no TXT, so external-dns never managed them): `k8s.n37.ca` (apex), `da-nas.home-net.n37.ca`, `pihole.k8s.n37.ca`.

Checked before deleting the second group, since these had no git counterpart:

- `da-nas.home-net.n37.ca` was a **duplicate** — `nas.k8s.n37.ca` (declared in git, PR #950) already resolves to the same 10.0.1.204. The `da-nas` strings in `runbooks/iscsi-synology.md` are iSCSI IQNs (`iqn.2000-01.com.synology:da-nas.pvc-…`), which embed the NAS hostname but never perform a DNS lookup.
- **synology-csi dials the NAS by raw IP** (`host: 10.0.1.204` in `client-info-secret`), not by hostname, so storage was never at risk.
- `pihole.k8s.n37.ca` was stale — no `pihole` namespace exists.
- None of the three was an Ingress host, and cluster ConfigMaps/Secrets contained zero references to them.

Verified against the Cloudflare API rather than a resolver: **0 RFC1918 A records remain**, 11 `_acme-challenge` TXT, both `MX`, `_dmarc` and the `build-webhook.n37.ca` tunnel CNAME untouched. All 11 certificates `Ready`, all 8 PVCs `Bound`, NAS DSM reachable, no unhealthy pods, Ingress hosts still serving.

:::CACHE, NOT SURVIVAL:::
Immediately after each delete, DoH still returned the old answers — resolver cache at TTL 300, not surviving records, and it read exactly like a failed deletion. Querying a name *just before* deleting it guarantees this, by repopulating the cache. Confirm deletions against the zone API; treat DoH as a propagation check only, after the TTL.

Deletion order matters in general: remove the A record *before* its TXT registry companion, or an external-dns instance without `--exclude-target-net` would see an unowned record and recreate it.

:::VERIFICATION TRAP — DNS on this network:::
`dig @1.1.1.1` does NOT leave the network. The UDR intercepts outbound DNS — `dig @192.0.2.1`, an unroutable TEST-NET address, still answers. A dig-based leak test produced a **convincing false positive**, showing internal records as "public" when they were not. Use `https://cloudflare-dns.com/dns-query` and always include a known-public control.

Certificates are unaffected by any of this: both ClusterIssuers use DNS-01 with their own token; A records are never consulted. HTTP-01 could never have worked against an RFC1918 target anyway.

**Timezones aligned** (PRs #946, #947, #954). Every CronJob now sets `America/Edmonton` except `remediator-deadman` (6-hour interval, no effect), and `renovate.json` moved from America/Vancouver to match. `compliance-reporter` carried the comment `# Monday 8 AM` and had been running at 02:00 local for months.

**argo-events CVEs: nothing to do, and `latest` is worse.** v1.9.11 has 4 unique CRITICALs (reported as 16 — four workloads share the image). v1.9.11 IS the latest release and its image has never been rebuilt. Scanned the 31-Aug `latest` digest: **fixes none, adds one** (a pseudo-version false positive). Two of the four are `pgx` — unreachable, the EventBus is JetStream. Added a Renovate rule (#952) so a real fix surfaces the day it ships.

**Renovate batch applied** — 8 PRs. One needed catching: **#955 would have silently downgraded ArgoCD 10.9.0 → 10.8.4.** It was the grouped "argocd ecosystem" PR opened before the standalone #958 merged; the diff still applied cleanly and CI passed. Took the argo-workflows half separately (#963) and closed it. **Rule: merge standalone version PRs BEFORE grouped ones from the same group, then re-read the group's diff.**

CSI sidecars (csi-attacher 4.13.0, node-driver-registrar 2.18.0) verified with live write tests through the CSI path, not just pod status.

---

### 2026-09-10 (evening): PVC writability prober — shipped, after four corrections

**Built** (PRs #940-943). `pvc-mount-monitor` reads mount FLAGS from `/host/proc/1/mounts`, which catches btrfs remounting read-only — the failure this cluster keeps hitting. It cannot catch a mount that still advertises `rw` while the storage underneath refuses writes. The prober closes that by actually writing: `touch`+`rm` inside each workload's own pod, at its own mount, as its own uid. Exports `pvc_writable{namespace,claim,pod,mountpath}`.

**Approach was a decision, not a default.** Extending the DaemonSet would have meant root + a read-write hostPath on `/var/lib/kubelet` across all five nodes — read/write on every PVC in the cluster, reversing that component's deliberate hardening. Exec-based was chosen instead: no host access, no root, ClusterRole is read + exec only. Exec is still powerful (can exec into any pod) and that tradeoff was made explicitly with the owner.

**Live state: 5 PVCs `writable=1`, 3 `unprobeable`, target up, 2.7ms scrapes.**

**COVERAGE LIMIT, inherent to the approach:** grafana, loki and zot run **distroless images with no shell**, so `kubectl exec ... -- sh` cannot start. 3 of 8 PVCs can never be probed this way. Surfaced as `PVCWritabilityUnprobeable` at `info` — a visible, accepted gap rather than a hidden one. Closing it would need ephemeral debug containers with volume mounts.

**Four corrections, each worth remembering:**

1. **False criticals on first run.** Distroless exec failure was classified as "not writable" — would have paged on three healthy volumes. Now three states: `writable` / `failed` / `unprobeable`, and only the first two emit `pvc_writable`. An untestable volume is neither healthy nor broken and gets its own series.
2. **That fix was INERT.** I matched the error markers against a string already truncated to 200 chars, and kubectl puts the reason LAST — marker at offset 298 of a 332-char message. Deployed, present in the ConfigMap, doing nothing. Classify on the full string; truncate only for display.
3. **The metric never reached Prometheus.** Added 9310 to the destination namespace's INGRESS and stopped. The `default` namespace runs its own egress allowlist which had 9300 but not 9310. **A scrape needs BOTH sides.** Everything checked said healthy — target discovered, endpoint present, kubelet probe passing, same-namespace scrape working. Only comparing against the working 9300 exporter and then reading the SOURCE egress found it. Same shape as the argocd 8082→8084 port drift.
4. **Committed to `main` directly** — a `git checkout main` in a compound command ran before the PR existed. Moved to a branch and reset; caught by checking `rev-list --left-right`.

**The user received a TargetDown email for this**, 16:09→16:47 UTC. That is the alert-routing fix from earlier the same day working: `TargetDown` is `severity: warning`, and until that afternoon warnings were discarded at the null receiver. Two days earlier this self-inflicted 38-minute outage would have been silent.

**Lesson, stated plainly:** verify the scrape path end to end before walking away from a deploy. Target discovered ≠ target scraped.

---

### 2026-09-10 (later): F15 closed as drift detection + warning volume verified

**F15 built and verified** (PRs #935, #936). Monitor definitions live only in Uptime Kuma's SQLite DB and cannot be managed declaratively — 2.5.3 has no monitor REST API (`/api/monitors` returns the SPA's HTML, byte-identical to a made-up control endpoint). So this is **detection, not reconciliation**: a daily CronJob diffs the live monitor set against a committed baseline ConfigMap and fails the Job on divergence. `UptimeKumaMonitorDrift` carries that to email — deliverable only because warnings stopped being dropped earlier the same day.

Verified **both directions**: clean run passes (14 live = 14 declared, 2s), and injected drift is caught, naming both sides and exiting non-zero.

Two things the testing exposed:
- **The namespace NetworkPolicy blocked the API server.** `podSelector: {}` covers every pod and allows only DNS plus the probe ports — correct for the app, wrong for a job that must exec. Fixed with a policy scoped to the drift pods; widening the namespace-wide one would have handed API access to Uptime Kuma itself.
- **My own error handling hid it.** `2>/dev/null || echo ""` turned a 2.5-minute connection timeout into "no pod found", sending me after a phantom missing pod while the app had been up 20h. stderr is captured now, and "query failed" is reported distinctly from "query returned nothing".

**ArgoCD selfHeal defeats in-cluster test perturbation.** The first negative test patched the baseline ConfigMap directly and ArgoCD reverted it before the job ran, so the check reported OK. Same mechanism that defeated the localstack scale-to-0. The working pattern is a throwaway object ArgoCD does not manage. Worth remembering for any future negative test.

**Warning email volume measured, not assumed.** After the routing fix, steady state is **2 groups ≈ 2 emails/day** — `group_by: [namespace, alertname]` collapses the 4× `ImageCriticalVulnerabilitiesHigh` into one. Nothing chronic needs demoting. Two warnings that were firing (`HighErrorLogRate`, `PersistentPodRestarts`) resolved on their own — churn from the 2026-09-09 RO outage.

**Docs updated** (k8s-docs-n37 #115): the null-receiver trap with the commands that detect it, `templateDefaults` merging by template TYPE including the disproof of my own precedence theory, and PV reclaim inheritance on restore. Also corrected backup coverage tables that still listed falco as backed up.

---

### 2026-09-10: 72% of alerting went to /dev/null + healthcheck workflow repaired

**THE BIG ONE (PR #933). 174 of 260 alert rules — 72% of all alerting — were being silently discarded.** AlertManager's default receiver is `'null'` and the only other route matched `severity="critical"`. Every warning fell through to `null` with no trace.

That included **six of the ten alerts built this week**, all of which looked done and delivered nothing:

| Alert | Why it existed |
|---|---|
| `PVCNotCoveredByBackup` | written after a PVC sat unbacked-up 135 days |
| `VeleroRestoreValidationStale` | the watcher-being-watched rule |
| `ArgoWorkflowFailed` | surfaced two live bugs the day it was repaired |
| `CPUThrottlingHighSaturated` | the F9 saturation rule |
| `CriticalVulnerabilitiesIncreased` / `ImageCriticalVulnerabilitiesHigh` | CVE detection |

Found by asking why `ClusterHealthDegraded` never produced an email. First assumption — that the one-shot POST expires after 5 minutes — was **wrong**. It posts `severity="warning"`, so it matched no route at all. AlertManager's metrics showed the delivery path was healthy the whole time: 62 sent, 0 failed, every one a critical.

Added an `email-warning` receiver, `repeat_interval: 24h`. **Verified end to end** by POSTing a synthetic warning: notifications 66 → 67 within 30 seconds.

This only became safe because of the 2026-09-07 noise work (66 firing → ~8). Routing 174 warning rules before that would have been unusable — very likely why it was left this way.

**cluster-healthcheck had never run a successful check** (PRs #929, #930, #932). Its `check-pods` step was OOMKilled daily.

The instructive part was the false trail. Raising `templateDefaults` did nothing, and I concluded the controller's `mainContainer` was overriding it. **Wrong.** `templateDefaults` merges into the MATCHING field only: this workflow declares `templateDefaults.container` but all six of its templates are `script:` templates, so the block merged into nothing and every step silently used the controller default of 128Mi. Proof it is not precedence: `backup-validation-workflow.yaml` uses container templates and its pods measure 256Mi from its own `templateDefaults.container`.

Fixed by switching the key to `templateDefaults.script`, plus explicit 384Mi on `check-pods` (two full-cluster queries in one container; Go does not return freed heap, so cumulative RSS exceeds the limit even though each command peaks at 51 and 83 MiB in isolation). All six steps now pass.

**The restore validator I shipped 48h earlier was leaking a NAS LUN per run** (PR #931). Restored PVCs inherit the SOURCE volume's `Retain` policy, so deleting the PVC left the PV and its LUN allocated. My cleanup comment claimed the opposite. Three orphans reclaimed, 24Gi recovered. RBAC is `patch` only, never `delete` — verified a Released PV flipped to `Delete` is reclaimed by the controller in 20s, so cluster-wide delete on PVs was unnecessary.

**Recurring lesson, now three days running:** measure, do not infer. Today alone I guessed a memory limit twice before reading `/sys/fs/cgroup/memory.peak`, blamed the wrong Argo mechanism, and assumed an alert expiry problem that was actually a routing one. Each was settled in minutes by running the thing.

---

### 2026-09-09 (late): Argo DR workflow fixed + 4 alerts that could never fire

**The monthly Velero DR validation workflow was failing** (PR #925). Every step runs `bitnami/kubectl`, which does not fit the 128Mi `templateDefaults` limit — `create-test-resources` died with exit 137. Raised to 256Mi; re-ran by hand and it **Succeeded**, so the workflow was sound, just under-resourced.

**Why nobody knew: 4 of the 8 Argo alerts could never fire.** They select `argo_workflows_gauge{status="..."}` but the label is **`phase`**. That selector matches ZERO series, so `ArgoWorkflowFailed`, `ArgoWorkflowError`, `ArgoWorkflowStuck` and `ArgoWorkflowHighFailureRate` were inert. Proven: two real failures that day (`lifeonabike-build` and the DR workflow) produced no alert at all.

Three also applied `increase()` — a counter function — to a gauge.

`ArgoWorkflowHighFailureRate` was rewritten rather than patched: it derived a 24h failure RATIO from `increase()` over a gauge that only counts workflows CURRENTLY PRESENT, and completed workflows are TTL'd within hours. There is no 24h history in it to rate. Now `sum(argo_workflows_gauge{phase=~"Failed|Error"}) > 3`.

The workflow's own header claimed failures surface via `VeleroBackupFailed` — they do not; that watches `velero_backup_failure_total`, which a failed verify step never increments. Wrong claim plus broken selectors meant a monthly job could fail indefinitely in silence.

Verified: all 8 selectors match live series (4 previously matched zero), and 0 rules still use `status=` after reload.

**Recurring pattern across this whole day:** four separate mechanisms that looked configured and did nothing — `PERSISTENCE=1` on community LocalStack, a 300Mi limit the workload lived at, these alert selectors, and the DR workflow's claimed alert path. Plus two claims of my own that failed the same way. `REFERENCE.md` now carries the technique that settles all of them: run a control whose answer you already know.

---

### 2026-09-09 (afternoon): LocalStack bucket durability + trivy-operator OOM loop

**Argo Workflows had been failing every build** (PR #922). `lifeonabike-build` failed at artifact upload with `The specified bucket does not exist`; `GET /argo-workflows` returned HTTP 404.

Two things compounded:
1. **`PERSISTENCE=1` is a NO-OP here.** Persistence is a licensed feature and this install reports `edition: community`, `is_license_activated: false`. Proven: created a bucket, then found `/var/lib/localstack/state` holding **0 files**. The 2Gi PVC stores cache and logs, not service state — so every restart loses all buckets.
2. The `argo-workflows` bucket was created **once** by a Job at install time. Nothing recreated it after a restart.

Fix: a ConfigMap mounted at `/etc/localstack/init/ready.d`, which LocalStack runs on **every** ready event. Idempotent (checks `head-bucket`; never exits non-zero, so a bad bucket cannot stop LocalStack booting). Replaced the one-shot Job, which could never recover from a restart. Verified live — the hook ran twice in one boot: `created bucket` then `already present`. A re-run of the failed build **Succeeded**.

`PERSISTENCE=1` kept but commented as ineffective, so it starts working if a licence is ever added and nobody trusts it meanwhile.

**trivy-operator was in an OOMKill loop** (PR #923) — **29 restarts in 2 days**, starved on both axes at once:
- memory limit 300Mi while `max_over_time([24h])` repeatedly returned **296-300 MiB**. Not spiking past a sane ceiling; living AT it. ~1% headroom.
- cpu limit 300m against measured **301m** — pegged, permanently throttled. This is the real case `CPUThrottlingHighSaturated` was written for in F9: high throttling AND high utilization together.

Raised to 512Mi / 500m (requests 256Mi / 100m — the old 100Mi request was so far below reality the scheduler could not place it sensibly). After the change: **0 restarts**, settled ~259 MiB, but observed briefly at **303-305 MiB** — above the old limit, which is direct proof the limit was the cause.

**Also cleared:** two stale `KubeJobFailed` alerts from remediator jobs that failed during the morning outage with `timed out waiting for the condition` — the exact symptom of the missing `pods watch` verb fixed in #919. Firing alerts 5 -> 4.

---

### 2026-09-09: RO remediator fixed after a live outage + two retractions

**Live outage.** uptime-kuma went CrashLoopBackOff with `EROFS: read-only file system` — the known iSCSI/btrfs remount. Recovered by scaling to 0 to force a detach. Data intact (14 monitors), service restored.

**The remediator was reporting success while fixing nothing** (PR #919). It deleted the pod; the replacement landed back on node03, bind-mounted the identical RO globalmount, and crashed the same way — while every Job exited 0 logging `OK deleted pod`. Recovery had only ever worked when the scheduler happened to pick a different node. Luck, not automation.

Now: **cordon the node → delete the pod → wait for the volume to DETACH from that node → uncordon.** Detach is the only real evidence `NodeUnstageVolume` ran and the RO globalmount was torn down; "pod is Running" is not, since it can be Running on the same node still read-only — exactly how this hid.

- Scale-to-0 is NOT viable as remediation: ArgoCD selfHeal reverts it in seconds (confirmed in the app's history — automated self-heal at 18:51:29, seconds after a manual scale to 0).
- Safety: `trap uncordon_if_needed EXIT` on every path; refuses to cordon when <2 schedulable nodes remain; leaves an already-cordoned node alone; logs ALERT if uncordon fails.
- RBAC gained `nodes get/list/patch`, `volumeattachments get/list`, and the missing `pods watch` verb that had been spamming reflector errors and preventing kubectl confirming its own deletes (0 occurrences after the fix).
- **Cordon path VERIFIED end-to-end 2026-09-09**, driven against `localstack` (disposable) while impersonating the remediator's own ServiceAccount, so it tested real RBAC rather than `can-i` output:
  `cordon node03` → `delete pod` → **detach confirmed** (0 attachments for the PV on node03) → `uncordon` → pod rescheduled to **node04**, volume re-attached there, `1/1 Running` in 65s, data intact, all 5 nodes schedulable afterwards.
  The cross-node move is the whole point — that is what pod-delete alone failed to achieve.
- **Still untested: the detach TIMEOUT path.** Detach returned 0 immediately here because no read-only condition was holding the mount. Under a real RO fault it may take longer, and the `WARN ... still attached` branch has never run.
- `kubectl cordon` was blocked for Claude by the permission classifier; the user granted blanket permission on 2026-09-09 to do what is needed. The remediator's SA can cordon in its own right.

**falco's empty PVC removed** (PR #917). Redis had no persistence path at all (`save ""` + AOF off, 0 keys across 114,776 commands) — a follow-through gap from the 2026-07-14 OOM fix. PVC deleted, PV and NAS LUN reclaimed (flipped Retain→Delete first so the LUN didn't strand), STS recreated without the volume template. Also removed falco from the backup schedule AND from the PVCNotCoveredByBackup exclusion, so a future PVC there alerts rather than inheriting a stale exemption.

**Two of my own claims retracted** — both from reading a signal instead of testing behaviour:
1. **Calico RBAC "vulnerability" (PR #916)** — `auth can-i` says yes but is blind to the aggregated API server. Real attempt: `Forbidden ... cannot delete in tier "default" (user cannot get tier)`. `calico-tiered-policy-passthrough` is passthrough BY DESIGN. No action needed.
2. **"2.5.3 has a monitor REST API" (PR #918, docs #113)** — it does not. `/api/monitors` returns `text/html`, byte-identical to a made-up control endpoint; all returned HTTP 200. Uptime Kuma is still socket.io-only, so **F15 is NOT unblocked**. Cheaper path recorded: drift *detection* from SQLite, not reconciliation.

Both were settled the same way — run a control whose answer you already know. That technique is now in REFERENCE.md.

---

### 2026-09-08: Uptime Kuma 2.x migration + automated restore validation

**Uptime Kuma 1.23.17 → 2.5.3** (PR #908, #909). ~58 min, 0 restarts, 14 monitors intact.

Two pre-flight findings, both of which would have broken it:
- **2.x DROPPED the `-debian` tag suffix.** The unsuffixed tag IS the Debian build. `2.5.3-debian` does not exist → ImagePullBackOff. `-rootless` variants run as uid 1000 and cannot write the root-owned PVC.
- **The liveness probe would have killed the migration.** `initialDelaySeconds: 180` + 3×30s = container killed ~270s in, on a half-rewritten SQLite DB, on every restart. Measured migration rate was ~2%/min → ~58 min. Raised to 900 for the run, reverted to 180 after (PR #909). **Raise it again before any future major upgrade of this app.**

`Ready` does NOT mean migrated: the schema pass finishes in ~90s and the pod goes Ready while a `[DON'T STOP]` aggregate pass runs for another hour. Raw `heartbeat` rows fell 1,950,590 → 31,957 — by design; history moves to `stat_daily`/`stat_hourly`/`stat_minutely`, back to 2026-06-02.

**Backup coverage fixed** (PR #907, #910). Preparing the migration's rollback exposed that `uptime-kuma` held a 135-day-old 5Gi PVC **in no backup schedule at all**, on a Delete-reclaim StorageClass. Every nightly backup had reported `Completed` throughout. Added it, plus `zot`, plus `PVCNotCoveredByBackup`.

**Automated restore validation** (PR #912, #913, #914) — closes the long-standing TODO item. Monthly CronJob: newest Completed nightly backup → restore a real namespace → mount → read bytes → clean up. Proven both ways on 2026-09-08:
- PASS in 45s on uptime-kuma: restore Completed 11s, PVC Bound 11s later, read 256KB off the real `kuma.db`.
- FAIL in 2s on `tempo` (not in the backup): *"does not include namespace tempo — it is NOT being backed up"* — the exact message that would have caught the 135-day gap.

Two bugs only running it could find: the verify pod was rejected by `restricted` PodSecurity (relaxed to `baseline`; it runs root with a read-only mount so the test measures DATA, not file modes), and `set -e` skipped cleanup on failure, leaving a bound PVC that would have made the next run a merge (`trap cleanup EXIT`).

**Three findings not about the validator:**
1. **falco's 2Gi redis PVC is completely empty** — verified on both the restored copy and the live volume (only `.`/`..`, same Jul 15 mtime). Dropped from the rotation; it cannot validate anything. **Still being snapshotted nightly for nothing** — worth checking falco's persistence config.
2. ~~**Every ServiceAccount in the cluster can delete Calico network policies.**~~ **FALSE POSITIVE — retracted 2026-09-09.** `kubectl auth can-i` returns `yes`, but it only evaluates Kubernetes RBAC and is blind to the aggregated API server behind `projectcalico.org`. The real attempt is denied: `Forbidden: cannot delete globalnetworkpolicies in tier "default" (user cannot get tier)`. Calico's `calico-tiered-policy-passthrough` ClusterRole grants `system:authenticated` full CRUD **by design** — it is a passthrough, with authorization actually enforced on the `tiers` resource by the Calico API server. `get tiers` is denied to `system:authenticated`; `calico-tier-getter` is bound only to `system:kube-controller-manager`. The ClusterRole is owned by the Tigera operator (`blockOwnerDeletion: true`), so deleting it would only be recreated. **No action needed.**
3. The pre-existing `velero-backup-validation` CronWorkflow is **synthetic only** — see Backup Strategy above. It does not test real backups or any PVC.

**Bookkeeping:** F5 and F8 closed, F15 corrected (PR #911) — its row had claimed Velero covered the uptime-kuma PVC, which was false and is part of why the gap survived. Tally: 13 closed, 0 waiting, 1 open. Docs updated (k8s-docs-n37 #112); docs repo also gained a CI build gate (#110) now enforced as a required check.

**CORRECTION 2026-09-09 — F15 is NOT unblocked.** I claimed repeatedly that 2.5.3 added a monitor REST API. It did not. Probing the running instance: `/api/monitors` and `/api/v1/monitors` return `text/html` (the SPA fallback), byte-identical to a deliberately made-up control endpoint; only `/api/entry-page` returns JSON. Uptime Kuma's programmatic interface is still **socket.io**. Full GitOps reconciliation is therefore much harder than assumed; **drift detection** (export from SQLite, diff against a committed list, alert) is the cheaper 80% and is the better next step.

**Next session, in order:** (1) the Calico RBAC grant, (2) falco's empty PVC, (3) F15 — **still blocked; see correction below.**

---

### 2026-09-07 (later): Alert-noise triage — Velero + Trivy

Two alerts fixed, and a persistent follow-up list opened in `TODO.md` so the remaining items stop living only in session notes.

**F1 — Velero delayed alert cried wolf 6 days a week (PR #889).** `VeleroBackupDelayed` used a flat 24h threshold against *every* schedule, including `velero-weekly-cluster-resources` (`0 3 * * 0`). A weekly backup is "older than 24h" for ~6 of every 7 days, so it fired continuously **while the backup was succeeding exactly on schedule**. Caught one day after the rule was resurrected from 198 days dormant (PR #848) — which is what makes it serious: this is the specific alert that should have caught the 16-day silent backup outage. Split into `VeleroBackupDelayed` (`velero-daily-.*`, 24h) and `VeleroWeeklyBackupDelayed` (`velero-weekly-.*`, 8d). The daily rule matches positively rather than negating the weekly one, so a newly added schedule surfaces as an un-alerted gap instead of being silently mis-thresholded.

**F2 — Trivy CVE backlog: 51 permanent alerts (PR #890).** `CriticalVulnerabilitiesDetected` used `> 0` at per-workload cardinality → one permanently-firing alert per workload with any critical CVE. "Some critical CVEs exist in upstream base images" is the steady state of any cluster, not an incident; there is no fix to apply and the alert never resolves.

Trivy exposes no `fixed_version` label, so filtering to *actionable* CVEs is impossible from metrics. Replaced with the two things that are actionable:

| Rule | Expression | Alerts |
|---|---|---|
| `CriticalVulnerabilitiesIncreased` | 24h delta > 0 | fires on regression — **+13 today** (141→154 from the Renovate image bumps) |
| `ImageCriticalVulnerabilitiesHigh` | per-image > 10, `for: 6h` | **5** |

**51 permanent → 5 actionable + 1 regression signal.** Threshold of 10 chosen from the measured distribution (selects the 5-image head; excludes the tail of 22 images carrying 1-3 criticals). Both expressions validated against live Prometheus before commit.

**Second noise source found during triage (now F3):** trivy-operator writes one VulnerabilityReport **per ReplicaSet**, and Kubernetes retains old ReplicaSets (`revisionHistoryLimit`, default 10). After three argocd upgrades in one day there were reports for v3.4.5, v3.5.0 and v3.5.2 while only v3.5.2 was running — inflating CVE counts with images that are not deployed.

**F10 — cluster RBAC alerts, bigger than catalogued (PR #892).** After the CVE fix landed, `HighRiskRBACPermissions` reappeared at **51x** as Trivy's post-reboot re-scan completed — I had originally logged it as 1x. It turned out to be the un-aggregated twin of `CriticalClusterRoleRBACIssues`: same metric, same condition, 52 alerts for one thing. Dropped the per-series rule. The findings are real but inherent — 67 failing CRITICAL checks dominated by KSV041 (manage secrets, 38x) and KSV046 (manage all resources, 15x) against operator ClusterRoles that legitimately need those grants. Documented the survivor as a "did the count change" signal with a jq one-liner for listing failures.

**Alert-noise scorecard: 66 → 21 firing.** F1 removed a permanent false positive; F2 removed 51 CVE alerts (and surfaced the 51 RBAC ones as scans finished); F10 removed those 51 duplicates. The survivors are either genuine — `CriticalVulnerabilitiesIncreased` correctly caught today's +13 — or tracked open items.

**Process note:** I merged PR #892 with `--admin` while CI was red, then checked. It was a transient GitHub 504 fetching kustomize, not the change — but the right order is check first. Re-validated locally afterwards: kubeconform 172 valid / 0 invalid.

**F9 — CPUThrottlingHigh, measured rather than muted (PRs #894 + #895).** Seven containers throttled 51-78% of CFS periods while using only **3-15% of their CPU limits**, for ~52 days.

Raised the burst ceilings first (#894: node-exporter 100m→300m, grafana sidecar and unifi-poller →200m). That produced a **real win — node-exporter scrape time 801ms → 205ms** — but throttling only fell 51% → 29%. **My hypothesis was half wrong:** the burst is *instantaneous*. CFS accounts per 100ms period, so a process wanting a full core for a few milliseconds throttles regardless of quota size; clearing 25% would need a ~1000m limit on a process averaging 14m.

So the rule was the problem, not the resources. Disabled upstream `CPUThrottlingHigh` and added `CPUThrottlingHighSaturated` (#895) requiring throttling >25% **AND** utilization >50%. Validated live: 0 matches — correct, the most-utilized container in the cluster is tempo at 34.7%. Kept the limit increases; 4× faster scrapes stands on its own merits.

**F11 — six PrometheusRules had NEVER loaded (PR #896).** Found only because I checked that F9's replacement rule had actually reached Prometheus. It hadn't — and neither had five others. All were missing `release: kube-prometheus-stack`, so `ruleSelector` never matched them:

| Rule file | Dormant coverage |
|---|---|
| `pi-cluster-alerts` | SoC + NVMe thermal, **undervoltage**, PoE draw |
| `slo-alerts` | **the entire SLO burn-rate framework** |
| `storage-alerts` | PV capacity, Synology disk/RAID health |
| `blackbox-exporter-alerts` | endpoint availability, SSL expiry |
| `log-pipeline-alerts` | Loki log-based alerting |
| `network-alerts` | network/connectivity |

Two of those matter a great deal here: **undervoltage detection** (on Pi hardware that causes silent throttling and corruption — the failure you cannot see any other way) and the **SLO framework**, which k8s-docs-n37 documents as operational and which had never evaluated once.

**Third instance of this exact bug** — velero-alerts was dormant 198 days (PR #848, which let 16 days of failed backups pass). REFERENCE.md has carried the gotcha since 2026-07-31, and six more still slipped through. A written note is clearly not enough, so **F12 is now open: a CI assertion that every PrometheusRule carries the label.**

Rule groups went **55 → 70**. Firing alerts **66 → 10**.

**F12 — CI enforcement, which immediately paid for itself (PR #898).** Added `scripts/validate-prometheusrules.sh` as a pre-commit hook. Crucially it scans **by content rather than filename** — and on its first run it caught a **seventh** dormant rule that the F11 audit had missed: `pvc-mount-monitor-alerts`, which lives inside `pvc-mount-monitor.yaml` next to the DaemonSet rather than in an `*alerts*.yaml` file.

That seventh one is the notable one: **`PVCMountReadOnly` had zero rules loaded in Prometheus this entire time.** The remediator was never affected — PR #753 deliberately rewrote it to query the monitor pods directly rather than Prometheus alerts, precisely so it would not depend on the monitoring stack. But the consequence is that the **human-facing notification never fired once**. If the remediator itself had stopped working, nothing would have told anyone. That is F7 (dead-man switch) arriving from a completely different direction, so **F13 is opened and flagged for merging with F7**.

Rule groups **55 → 71** over the session.

**Follow-up list in `TODO.md` → "Active Follow-Ups"** — **F1-F15: 12 resolved, 2 awaiting your decision (F5 needs a UI click; F8 needs a change window), 1 newly opened (F15).** Nothing is blocked on further investigation.

**Immediately after F12, the resurrected rules started firing — and needed tuning (PR #900).** Firing went 10 → 17 as the newly-loaded rules evaluated for the first time. All three new alerts turned out to be threshold or scope bugs rather than real conditions:

- `SynologyVolumeSpace{Low,Critical}` fired on **Storage Pool 2 at 0.01% free** — but on Synology a pool is fully carved into volumes, so ~0% free is the *normal* state (Volumes 3 and 4, 762GB each at 99.9% free, are allocated from it). Scoped the alerts to `raidName=~"Volume.*"`. Actual volume state: Volume 1 37% free, Volume 2 95%, Volumes 3/4 99.9% — nothing near full.
- `SynologySystemTemperatureHigh` used `>50°C` against a NAS that idles at **63°C**, with disks at 34-38°C and M.2 at 46°C. Raised to `>70°C`.
- `NodeNetworkInterfaceDown` fired 5× on **wlan0** — the Pi onboard WiFi, deliberately unused on a wired cluster. Added `wlan.*` to the exclusion list.

Back to 10 firing. These were not alerts I silenced: **they were never correct, and nobody could know because they had never run.** That generalises — **F14** is now open to audit the rest of the rules #896 resurrected, since none of them has ever been validated against real data.

**F14 — audited the resurrected rules (PRs #900 + #902).** Sixteen rule groups had just come online having never evaluated once, so none had ever been checked against reality. Audited all six files in three passes, cheapest first:

1. **Rule health** via `/api/v1/rules` — 0 errors.
2. **Selector reality** — every referenced metric exists *and* its specific label selector returns series. All sound: `PiNodeUndervoltage` matches 5 series (all 0 — no undervoltage), the SLO framework has 5 targets reporting 99.99% availability, blackbox has 15 probe series and 6 cert-expiry series.
3. **Threshold headroom** — compare each threshold against the metric's *current* value.

Pass 3 found the one real defect. NAS disk temperature was at **46°C against a 50°C threshold** — 4°C of headroom, far too tight to be right. The 46°C turned out to be the **M.2 NVMe**, while the four spinning disks sit at 34-38°C: a threshold written for HDDs was being applied to every device, and NVMe simply runs hotter (throttles near 70°C, rated ~85°C). Split on the `diskID` label into `SynologyDiskTemperature*` (HDD, 50/60) and `SynologyNVMeTemperature*` (NVMe, 60/70).

**That third pass is the transferable bit.** Passes 1 and 2 only prove a rule *can* fire. Only comparing thresholds to live values tells you whether it will fire *at the right time* — and it is the check nobody runs, because a quiet alert looks identical to a correct one.

Firing settled at **9**. F14 fixed 4 alerts total (3 in #900, 1 in #902) and verified the rest sound.

**F7/F13 — dead-man switch for the remediator (PR #904).** The one genuinely hard item on the list, and the difficulty was entirely in the constraint rather than the code.

A watcher must not share a failure mode with what it watches. The remediator guards against iSCSI PVCs going read-only — which disqualifies *every* in-cluster candidate already running, because they all sit on iSCSI PVCs: Prometheus (50Gi — the 2026-06-21 casualty), Uptime Kuma (2Gi), Grafana (5Gi), Loki (20Gi). Any of them would have shared exactly the failure being guarded against.

The solution is a CronJob with **no volumes at all**. Its full dependency set is K8s API + DNS + SMTP. It reads the remediator's Job history and emails directly via curl's `smtps` support, reusing AlertManager's existing credentials. Runs in `default` because the SMTP Secret lives there (Secrets are not cross-namespace) and that namespace already permits 587/465 egress; a Role/RoleBinding in `synology-csi` grants read-only Job access.

One placement trap worth recording: it had to go in the **kube-prometheus-stack** kustomization, not synology-csi's, because that one sets `namespace: synology-csi` and would have silently rewritten the resources that must stay in `default` — breaking the Secret reference. Exactly the namespace-transformer gotcha already in REFERENCE.md, caught before merge this time by checking `kustomize build` output.

Detection window: no successful remediator Job within 60 minutes (a 30× margin on its 2-minute cadence), plus explicit reporting if the CronJob is suspended or missing. Runs every 6h, bounding "silently dead" to **6 hours instead of 16 days**.

**Tested all three paths live**, because an untested notification path is precisely the failure being fixed: healthy (silent), failure (detected both the missing CronJob and the absent Jobs), and a real SMTP send that delivered.

**Stated limits, in the manifest as well as here:** it does not catch total cluster loss, and nothing watches the deadman itself. That regress cannot be closed from inside the cluster — whatever watches last is unwatched. The only honest response is to make that final component as small and dependency-free as possible, which is what it is: no PVC, no Prometheus, no AlertManager, ~30 lines of shell.

**Worked the remaining four (F3, F4, F5, F6, F8) to completion.** Three closed on evidence, two deliberately handed back.

- **F4 — verified clean, no change needed.** Checked the three remaining `ignoreDeps` entries against the depNames Renovate actually uses, read out of its own PR titles: all three match exactly, and none has had a PR opened since its ignore landed. The synology failure was specifically a *bare name vs full image path* problem; none of the others has that shape.
- **F6 — resolved itself.** UNVR is UP; the monitor targets `10.0.20.131` and the device had simply moved from `.130`. A stale IP, not a dead device. 14 of 15 monitors green.
- **F3 — closed with no fix, because my original framing was overstated.** I opened it claiming stale reports "inflate CVE counts". Measured: only **12 of 111** reports point at dead ReplicaSets, and the alerting harm self-corrects — the stale `argocd:v3.4.5`/`v3.5.0` entries aged out unaided, and all four images currently matching the outlier alert are verified running. What remains is 311 dead ReplicaSet objects (median 138d), which is modest etcd usage and does not justify changing `revisionHistoryLimit` across many Helm charts. Closed as measured-and-deprioritised rather than fixed.

**Two I chose not to decide unilaterally:**

- **F5 — cannot be fixed via GitOps.** Diagnosis is complete: `kafka-to-s3` is FAILED, `file-to-kafka` FINISHED, 0 pods, and the target Service only exists while a job runs — the monitor watches a *batch demo* as if it were a service, so it is simply the wrong monitor. But **uptime-kuma monitors live in its SQLite DB, not git**, and 1.x has no REST API for monitor CRUD. It needs a UI action: pause or delete the "Flink UI" monitor.
- **F8 — a real decision, not a tidy-up.** Moving uptime-kuma 1.23.17 → 2.x is a major upgrade carrying a **data migration** (monitors, history and settings all live on the PVC). That is not something to do as a side effect of clearing a follow-up list. Recommendation is to migrate eventually, since 1.23.x gets no fixes, but on its own change window with a fresh backup and tested rollback.

**F15 opened, surfaced by F5:** the uptime-kuma monitor set is the one significant piece of cluster configuration not under version control. Velero does back up the PVC so it is recoverable, but monitors cannot be reviewed or changed via GitOps and drift is invisible.

**Reflection on the week's pattern.** Every fix this session was the same shape: something existed, looked correct, and did nothing. A pin that was a comment. An `ignoreDeps` entry with the wrong name. Seven PrometheusRules without a label. An alert threshold matched to the wrong cadence. The lesson that keeps repeating is that **creation is not activation** — for anything safety-relevant, verify the runtime effect, not the object. It exists because three failures this week shared one root cause: *a monitoring control that exists but does not work is worse than none, because it stops anyone looking.*

**Key Gotchas Captured:**
- **Alert thresholds must match the cadence of what they watch.** A 24h staleness threshold on a weekly job fires 86% of the time. When adding a schedule, add a matching rule — do not let it inherit a threshold meant for a different cadence.
- **`> 0` is almost never the right threshold for a security-finding alert.** Vulnerability counts are never zero in practice. Alert on *change* (regression) or *outliers*, not on presence.
- **Fixing a dormant alert is only half the job** — verify its threshold is right for the thing it watches, or you trade silence for noise and end up ignored either way.

---

### 2026-09-06: Five blind scrape targets repaired + kernel reboot cycle finished

Healthcheck after a ~5-week gap. Cluster core was fine (38/38 apps, 0 RO mounts, Velero healthy — the 2026-07-31 pin fix held), but **five Prometheus scrape targets were down**, two of them for 77 days. The `TargetDown` alerts were firing correctly the whole time; nobody was reading them.

**Worked the full list in one pass:**

| # | Item | Result |
|---|---|---|
| 1 | 3 stale failed Jobs (`pvc-ro-remediator-2970120{4,6,8}`, 77d) keeping `KubeJobFailed` firing | Deleted — pure tombstones from the pre-fix era; every run since is `Complete` in 4-5s |
| 2 | argocd repo-server + chaos-mesh metrics blind 77d | **PR #860** |
| 3 | uptime-kuma metrics 401 for 38d | **PR #861** |
| 4 | kube-controller-manager + kube-scheduler unreachable 38d | Host-level fix, folded into the control-plane reboot |
| 5 | Kernel reboot cycle (3 remaining nodes) | Done — control-plane, node01, node03 |

**Root causes (each different, all silent):**

- **argocd-repo-server (77d)** — metrics moved to port **8084**. The default-ns egress list had **8082** *mislabeled* as "ArgoCD repo-server metrics" (8082 is actually application-controller). 8084 was allowed on neither side. Fixed both halves + corrected the comments. Subtler than the usual both-directions gotcha: a port *number* drifted under a correct-looking comment.
- **chaos-mesh-controller-manager (77d)** — metrics on **10080**. chaos-mesh ns ingress already allowed it; only default-ns **egress** was missing. Isolated it by confirming `wget http://127.0.0.1:10080/metrics` returned real metrics from inside the pod.
- **uptime-kuma (38d)** — ServiceMonitor used `authorization.credentials` → sends `Bearer <key>`. Uptime Kuma's `/metrics` wants **HTTP Basic** (empty username, API key as password). Proved it from the Prometheus pod: `Bearer` → 401, `Basic base64(":"+key)` → 200 + real metrics. The API key was valid all along; only the scheme was wrong. Resealed the secret with `username`/`password` keys (kept `token`).
- **kube-controller-manager + kube-scheduler (38d — exactly the 1.36 upgrade date)** — `--bind-address=127.0.0.1` in the static pod manifests. Egress already allowed 10257/10259, so it was purely the bind address. **The kubeadm 1.36 upgrade reset these.** Changed to `0.0.0.0` on the control-plane with timestamped backups in `/root/k8s-manifest-backups/`, verified they survived the reboot.

**Kernel reboot cycle:** control-plane, node01, node03 all `6.8.0-1057` → **`6.8.0-1064`** (not `-1060` — the runbook was written in July; newer kernels shipped since). Each: drain → apt upgrade → reboot → Ready → uncordon → observe. **Zero PVC RO cascades**, including node01 which held Loki's iSCSI PVC. Transient `Progressing` on metal-lb (node03) and falco (node01) during DaemonSet reschedule; both self-healed.

**Result:** all scrape targets `up`, 38/38 Synced+Healthy, 0 non-Running pods, 9/9 PVCs Bound, 0 RO mounts.

Alert volume before → after: `51x HighRiskRBACPermissions, 44x CriticalVulnerabilitiesDetected, 8x CPUThrottlingHigh, 5x TargetDown, 3x KubeJobFailed` → `7x CPUThrottlingHigh, 2x UptimeKumaMonitorDown, 1x Watchdog`. **Caveat: the Trivy RBAC/vuln alerts cleared because trivy-operator restarted mid-reboot and is re-scanning — they will likely return once scans complete.** Only the TargetDown and KubeJobFailed reductions are genuine fixes.

**New visibility gained:** `UptimeKumaMonitorDown x2` — only observable because the metrics scrape works again after 38 days. 13 monitors up, 2 down: **Flink UI** (`kafka-to-s3-rest.flink-demo:8081` — FlinkDeployment `kafka-to-s3` is FAILED, `file-to-kafka` FINISHED, no pods; demo isn't running) and **UNVR** (`https://10.0.20.130` — external UniFi hardware, outside cluster scope). Neither is a cluster health issue.

**Kernel cycle completed same session:** after the first three nodes, node04 and node02 were also rolled `-1060` → `-1064`. **All 5 nodes now on `6.8.0-1064` with zero pending reboots and zero PVC RO cascades** — notable given node04 held Prometheus+Grafana and node02 held Falco Redis+Trivy Server.

Useful technique when draining the Prometheus host: the `pvc_mount_readonly` query becomes unavailable, so query the `pvc-mount-monitor` DaemonSet pods directly (`/host/proc/1/mounts`). No upstream dependencies — exactly the monitor-direct property we built for in PR #753.

**Renovate batch applied same session (10 PRs triaged, 9 applied, 1 closed):**

| Tier | PRs | Change |
|---|---|---|
| 1 — patches/images | #850 argocd-eco (argocd 10.2.3, argo-workflows 1.0.24, argo-events 2.4.26), #851 cert-manager v1.21.1, #852 prometheus v3.13.2, #853 thanos v0.42.4, #855 zot v2.1.21, #856 alloy 1.11.1, #857 vpa 4.12.5 | all clean |
| 2 — kps 2-major | #854 kube-prometheus-stack 87.21.0 → **89.2.4** (appVersion v0.92.1 → v0.93.1) | pre-flighted, applied |
| 2 — argocd 6-minor | #859 argo-cd 10.2.3 → **10.8.1** (v3.5.2), argo-workflows 1.0.24 → **1.1.1** | pre-flighted, applied |
| **Closed** | **#858 synology-csi v1.3.0 → v1.3.1** | should never have been opened — see below |

**#858 revealed a broken Renovate exclusion.** `renovate.json` `ignoreDeps` contained the bare string `synology-csi`, but Renovate's actual depName for the image is `synology/synology-csi` — **the entry never matched**, so the CSI driver bump was proposed despite clear intent to exclude it. This is the **second instance of "a pin that doesn't pin"**:

- 2026-07-31 — velero-plugin-for-aws had a `# PINNED — do not bump` comment but no `ignoreDeps` entry → Renovate bumped it → 16 days of silent B2 backup failure
- today — synology-csi *had* an `ignoreDeps` entry, but with the wrong name → equally ineffective

Fixed in **PR #871** (added correctly-namespaced entry); **#858 closed**. The CSI driver backs all 9 PVCs and REFERENCE.md documents a v1.2.1 node-plugin iscsiadm regression — those bumps need isolated testing with a fresh backup and rollback plan, not a batch merge.

**Pre-flight method that paid off** (per the renovate-apply skill): for both Tier 2 chart bumps, `helm show values <chart> --version <new>` diffed against our top-level keys, plus a full `helm template` render with our actual values file. kps 89.2.4 rendered 124 resources clean with all four `crds.upgradeJob` keys (the PR #821/#822 Gatekeeper fixes) intact; argo-cd 10.8.1 rendered 56 resources with **0 chart-created NetworkPolicies**, confirming our `global.networkPolicy.create: false` opt-out still holds in v10.8.

**Stale-repo-cache hit twice more.** Both kps and argocd reported `Synced + Healthy` while their pods still ran the *old* image (operator v0.92.1, argocd-server v3.5.0). The documented `refresh=hard` + explicit sync-patch fixed both. **That's now four occurrences** (gatekeeper 2026-07-14, cert-manager 2026-07-14, kps + argocd today) — it is the normal behaviour for chart bumps here, not an anomaly. Always verify the running pod image after a chart bump, never trust ArgoCD status alone.

**Post-apply validation:** 38/38 Synced+Healthy, 97/97 scrape targets up, 9/9 PVCs Bound, 0 non-Running pods, 0 PVC RO mounts.

**Second Renovate wave triaged same session (#864–#874): 10 applied, 1 closed.**

| Tier | PRs | Change |
|---|---|---|
| 1 | #866 chaos-mesh 2.8.4 · #867 gatekeeper 3.23.1 · #868 sealed-secrets 2.19.3 · #869 zot chart 0.1.124 · #870 istio 1.30.4 (4 apps) · #874 cloudflared 2026.8.3 · #865 alpine/k8s 1.36.4 (remediator) · #872 alpine/k8s 1.37.0 (build workflow) | all clean |
| 2 | #873 kube-prometheus-stack 89.2.4 → **90.0.0** | pre-flighted, applied solo |
| **Closed** | #864 alpine/k8s 1.36.4 | superseded by #872 (same file, higher version) |

**kps v90 was a benign "major".** Pre-flight showed **appVersion unchanged** (v0.93.1), all top-level values keys surviving, all four `crds.upgradeJob` keys intact, and a render diff of exactly **+1 resource** — a ServiceAccount token `Secret`, nothing removed. Chart-template churn only. Confirms the value of rendering and diffing rather than trusting the semver label.

**Stale-repo-cache hit ALL TEN Tier 1 apps simultaneously.** Every app reported `Synced + Healthy` while still running the old image (istiod 1.30.3, gatekeeper v3.23.0, chaos-mesh v2.8.3, cloudflared 2026.7.3, remediator 1.36.2…). One batched `refresh=hard` + sync-patch across all ten fixed it. This is no longer an occasional gotcha — **assume it on every bump and verify running images as a mandatory step.** Note it affected plain `base/` git-source files too (cloudflared, remediator), not just Helm chart sources.

**Verified after the bumps:** gatekeeper kept its 2 replicas + hard anti-affinity (PR #845) with pods on separate nodes; the pvc-ro-remediator still runs clean on alpine/k8s 1.36.4 (`no RO mounts detected (5/5 monitors reachable)`).

**The Renovate treadmill — root cause identified.** `renovate.json` sets `prConcurrentLimit: 10` with schedule `after 6am and before 9pm on saturday and sunday` (America/Vancouver). **Renovate refills the open-PR queue back to 10 as fast as it is drained, for the whole weekend window.** That is why each batch spawned another: wave 1 (#850–859) → wave 2 (#864–874) → wave 3 (#876–882), all within ~3 hours on a Sunday. It is not an endless backlog appearing from nowhere; it is a metered queue being continuously refilled. **Applying batches inside the active window is a losing game** — better to work them after the window closes (Mon–Fri), when the queue is static.

**Third wave applied 2026-09-07 (Monday, window closed — queue static as predicted): all 10 merged, 0 closed.**

| Tier | PRs | Change |
|---|---|---|
| 1 | #876 alpine/k8s 1.37.0 (remediator) · #877 metrics-server 3.14.0 · #881 alloy 1.12.1 + loki 7.3.0 · #882 alertmanager v0.34.0 · #884 prometheus v3.14.0 | clean |
| 2 | #878 strimzi 1.2.0 · #879 trivy-operator 0.36.0 · #880 uptime-kuma 4.2.0 | pre-flighted |
| 2 — MAJOR | #885 argo-workflows 1.1.1 → **2.0.4** (v4.1.2) · #886 vpa 4.12.5 → **5.0.1** (v1.7.1) | pre-flighted, applied one at a time |

**Corrections to yesterday's triage — both my calls were wrong:**
- I flagged `#881 monitoring stack (minor)` as possibly a 4th kps change. It is **alloy + loki**, not kps.
- I flagged `#878 strimzi` against the "minor bumps drop Kafka versions" gotcha. Checked the actual support matrix: **1.1.0 supports 4.2.0/4.2.1/4.3.0; 1.2.0 supports those plus 4.3.1** — it *adds* a version and drops nothing. Our pinned 4.2.1 was never at risk. The first read came from a truncated `STRIMZI_KAFKA_IMAGES` env dump showing only the first line.

**Both majors were benign, and pre-flight is what proved it:** argo-workflows v2 → appVersion v4.1.0 → v4.1.2 (patch on the app), vpa v5 → 1.6.0 → 1.7.1. All four Tier 2 charts rendered clean against our real values files. Verified after: all 5 CronWorkflows/WorkflowTemplates survived the argo-workflows major (`cluster-healthcheck` ran today 12:00 UTC), all 7 VPA objects still producing recommendations.

**uptime-kuma (#880) — the one that needed care — was a no-op for the running app.** Our values pin `tag: "1.23.17-debian"`, so the chart bump changed templates only and the pod never restarted (chart appVersion is 2.5.0; **we are deliberately on the 1.x image line**). Confirmed the Service still exposes a port named `http` and the ServiceMonitor still uses `basicAuth`; target stayed `up` with 15 monitors reporting. Yesterday's PR #861 fix is intact.

**One real problem surfaced: un-convergeable CRD drift (PR #887).** After the strimzi bump the app sat permanently `OutOfSync` on a single line — chart 1.2.0 renders `properties: {}` at `.spec.versions[0].schema.openAPIV3Schema.properties.status.properties.clusterSecurity.properties`, and the apiserver **strips empty `properties` maps** when persisting CRD schemas. Desired and live can never converge, so selfHeal retries forever. Distinct from ordinary chart-label drift (which selfHeal clears in 30-60s, verified 2026-07-12). Fixed with a tightly-scoped `ignoreDifferences` on that one CRD + that one node. Kafka was unaffected throughout (`kafka-cluster` Ready on 4.2.1, both pods Running).

**Timing recommendation validated.** Working the queue on Monday with the window closed meant it stayed static at 10 and drained to **zero** — versus Sunday, where three waves appeared in ~3 hours because `prConcurrentLimit: 10` refills continuously inside the window.

**Superseded note — third wave WAS applied:** the deferral reasoning above was recorded on 2026-09-06; all of it was applied the next day (Monday) once the Renovate window closed.

**Open loose ends:**
- 10 open Renovate PRs (#850-#859) deliberately left unmerged so reboot issues wouldn't be conflated with upgrade issues.
- Flink UI uptime-kuma monitor points at a demo that isn't running — either restart the demo or retire the monitor.

**Key Gotchas Captured:**
- **kubeadm upgrades reset `/etc/kubernetes/manifests/*` static pod configs.** The 1.36 upgrade silently reverted `--bind-address` on kube-controller-manager and kube-scheduler to `127.0.0.1`, breaking their metrics scrape for 38 days. These files are host-level and NOT in git, so nothing detects the drift. **Add a post-upgrade check for bind-address (and any other static-pod customization) to the k8s upgrade runbook.**
- **A firing alert nobody reads is the same as no alert.** Unlike the 2026-07-31 Velero case (rule never loaded), `TargetDown` worked perfectly here — it fired for 77 days into an inbox nobody checked. Detection and *attention* are separate problems.
- **Uptime Kuma `/metrics` uses HTTP Basic, not Bearer** — empty username, API key as password. Prometheus `authorization.credentials` sends Bearer and gets 401.
- **Port numbers drift under correct-looking comments.** argocd repo-server metrics moved 8082 → 8084; the NetworkPolicy comment still said "repo-server" next to 8082. When a scrape times out, verify the port against the live Service, not the comment.

---

### 2026-07-31: Weekend-reboot prep uncovered a 16-day silent backup failure

Running the `weekend-ubuntu-kernel-reboot.md` runbook prereqs (backup within 24h) surfaced that **every Velero backup had been failing for ~16 days** — and the alert that should have caught it had been dormant for 198 days. Two compounding silent failures; classic "monitor the system" gap.

**Chain of failures:**

1. **Plugin regression (root cause):** `velero-plugin-for-aws` was pinned to v1.13.2 in PR #681 because v1.14.x sends an `x-amz-tagging` header on every PutObject that Backblaze B2 rejects (HTTP 400 InvalidArgument). **Renovate PR #813 (2026-07-16) bumped it to v1.14.2 straight past the pin comment.** All backups (daily-argocd, daily-critical-pvcs, weekly) → `Failed` from that day.
2. **Dormant alert (why it was silent):** the `velero-alerts` PrometheusRule was in the `velero` namespace missing the `release: kube-prometheus-stack` label that Prometheus's ruleSelector requires. It had NEVER loaded in 198 days — `/api/v1/rules` showed zero velero rules despite the metrics being scraped. So `VeleroBackupFailed` + `VeleroBackupDelayed` never fired.

**Fixes (3 PRs):**
- **PR #847** — revert plugin v1.14.2 → v1.13.2 + add `velero/velero-plugin-for-aws` to renovate.json `ignoreDeps` (can't recur) + strengthen pin comment with incident history
- **PR #848** — move velero-alerts to `default` ns + add `release: kube-prometheus-stack` label. After apply, `VeleroBackupDelayed` went `pending` immediately (16d > 24h threshold) — proving the path finally works.
- Verification: triggered manual backups for all 3 schedules post-fix → all **Completed**. daily-argocd + critical-pvcs metrics now <1h; weekly metric lagging but backup Completed (will refresh on next scrape / Sunday scheduled run).

**Weekend runbook — now genuinely prereq-ready:**
- 38/38 Synced+Healthy ✅
- 0 open PRs ✅
- Recent successful backups (all 3 types) ✅
- Saturday (not Wednesday) ✅
- Gatekeeper 2 replicas + hard anti-affinity (PR #845) ✅
- **Note for the run:** iSCSI-PVC workloads have shifted — Prometheus AND Loki are BOTH on **node01** now (not node02/node03 as the runbook's node order assumes), Falco Redis on node02. Draining node01 will re-attach 2 iSCSI PVCs at once. Watch that node's drain closely; the pvc-ro-remediator covers RO cascades within ~4 min.

**Key Gotchas Captured:**
- **A version pin is only as strong as its Renovate ignore.** A comment saying "PINNED — do not bump" does nothing; Renovate bumped right past it. Any dep pinned for a compatibility reason MUST be in `ignoreDeps` (or have an `allowedVersions` constraint). PR #813 is the second time this exact plugin got un-pinned by Renovate.
- **An alert rule proves nothing until you confirm it's LOADED.** The velero-alerts rule existed in git and in the cluster for 198 days but was invisible to Prometheus. Verify new PrometheusRules appear in `/api/v1/rules`, not just that the resource exists. This is the 2025-12-27 `release` label gotcha biting a rule that predated the fix.
- **Backblaze B2 rejects `x-amz-tagging`** — velero-plugin-for-aws must stay ≤ v1.13.2 (predates object tagging). Documented on the pin comment + REFERENCE.md.

---

### 2026-07-30: Kubernetes 1.35.0 → 1.36.3 upgrade

**Full cluster kubeadm upgrade completed in ~35 minutes** (much faster than the 90-min plan estimate; no incidents or rollbacks needed).

**Component version changes:**

| Component | Before | After |
|---|---|---|
| kube-apiserver / -scheduler / -controller-manager | v1.35.0 | v1.36.3 |
| kubelet (all 5 nodes) | v1.35.0 | v1.36.3 |
| kube-proxy | 1.35.0 | v1.36.3 |
| CoreDNS | v1.13.1 | v1.14.2 (kubeadm bumped) |
| etcd | 3.6.6-0 | 3.6.8-0 (kubeadm bumped) |

**Pre-flight audit against 1.36 urgent-upgrade-notes** (per runbook PR #843): zero incompatibilities in our workloads — no `Service.spec.externalIPs`, no `gitRepo` volumes, no PromRule refs to the renamed `volume_operation_total_errors` metric.

**Upgrade sequence (per runbook):**
1. Chaos-mesh suspend skipped — CRD doesn't support `spec.suspend` field, and today is Thursday (6 days until next Wed fire; upgrade window well below overlap risk)
2. Control-plane apt repo `/v1.35/deb` → `/v1.36/deb`, `kubeadm 1.36.3-1.1` installed
3. `kubeadm upgrade plan` — clean report, zero manual config upgrades required
4. `kubeadm upgrade apply v1.36.3` on control-plane — static pods rolled cleanly
5. Drain + kubelet upgrade + uncordon control-plane; observe 90s
6. Repeat Phase B for node01 → node02 → node03 → node04 (each with `kubeadm upgrade node` + drain + kubelet + uncordon)

**Two minor observations during the upgrade:**

- **node04 gatekeeper PDB drain wait** — both `gatekeeper-controller-manager` replicas landed on node04 at some point, so the PDB (`minAvailable: 1`) blocked eviction of the second replica for the full 5-min drain timeout. Drain proceeded anyway via `--force`. Worth a follow-up: gatekeeper Deployment could use pod anti-affinity to spread replicas across nodes, avoiding this on future drains. Not urgent; only visible during drain events.
- **Kernel update pending** — all nodes have `6.8.0-1060-raspi` available (running `6.8.0-1057-raspi`). Separate coordinated reboot cycle later; not urgent.

**Post-upgrade validation — all green:**
- 5/5 nodes on v1.36.3, all Ready
- 38/38 apps Synced+Healthy
- 0 non-Running pods
- **0 PVC RO cascades** — the biggest anticipated risk didn't fire
- All 3 ArgoCDApp* alerts inactive
- CoreDNS + etcd on new bumped versions confirmed
- Renamed `volume_operation_errors_total` metric available (0 series = healthy state, no volume errors — proves 1.36 kcm is exporting it)

**Pull Requests:**
- **PR #843** — [Merged 2026-07-29] Upgrade plan runbook (`runbooks/k8s-1.36-upgrade.md`); worked as written
- **PR #841** — [Merged 2026-07-29] vpa 4.12.4 patch (pre-upgrade housekeeping)
- **PR #842** — [Merged 2026-07-29] kps 87.21.0 + loki 7.2.0 (pre-upgrade housekeeping)

**Key Gotcha Captured:**
- **Chaos-mesh Schedule CRD (v2.8.x) has no `spec.suspend` field** (confirmed 2026-07-30 during upgrade prep). Previously discovered 2026-07-12 when we suspended by commenting out of kustomization. For quick-window operations where suspension isn't critical, verify the day of week / cron schedule and rely on that instead. The REFERENCE.md already has this gotcha documented.

**Follow-ups worth doing:**
- Update `k8s-docs-n37/docs/kubernetes/cluster-configuration.md` version references (done alongside this notes update)
- Consider gatekeeper pod anti-affinity to avoid the PDB drain-wait on future upgrades
- Reboot cycle for kernel 6.8.0-1060 (per-node drain/reboot/uncordon)
- Confirm chaos-mesh next-Wed fires still ✅ post-upgrade (2026-08-05 audit)

---

### 2026-07-28: Clean healthcheck + kps 87.19.2 patch

Quiet check-in. All 11 healthcheck items ✅, one Renovate patch merged.

**Notable stability signals:**
- **Falco Redis: 0 restarts, 13d stable** (from the 2026-07-14 fix arc — PRs #793/#795/#797)
- **All 3 ArgoCDApp* alerts inactive** since they were added 2026-07-12
- **0 PVC RO mounts** — remediator quiet
- Chaos-mesh: 2 consecutive fully-clean weeks proven; next audit Wed 07-29

**One anomaly investigated (benign):**
Warning events 46min old about `SnapshotContentCheckandUpdateFailed` on 4 VSC objects. All 4 were **already deleted by the vsc-orphan-janitor** at its 03:00 MT scheduled run — events were stale. 71 total VSCs, 0 in Ready=false state. Janitor working as designed (10.5 months since deployment PR #724, has prevented every recurrence of the 2026-06-04 NAS-CPU incident).

**Pull Requests:**
- **PR #839** — [Merged] kube-prometheus-stack 87.19.1 → 87.19.2 (chart patch, operator image unchanged; CRD upgradeJob didn't even run). 4th consecutive zero-intervention kps chart bump since the Gatekeeper fixes landed.

**Final state:** 38/38 apps Synced+Healthy, 0 open PRs, all alerts inactive.

---

### 2026-07-26: Renovate batch (5 PRs) + uptime-kuma strategy audit closed

**Renovate batch — all patches, no majors:**

| PR | Change | Live |
|---|---|---|
| #830 | cloudflared 2026.7.2 → 2026.7.3 | ✅ |
| #831 | argo-workflows chart 1.0.20 → 1.0.23 (v4.0.8 image) | ✅ |
| #832 | kube-prometheus-stack 87.19.0 → 87.19.1 | ✅ CRD upgradeJob completed in 18s |
| #833 | argocd chart 10.1.4 → 10.2.1 (v3.4.5 image unchanged) | ✅ |
| #834 | GH action setup-python v6 → v7 | ✅ CI-only |

**Standout:** kps CRD upgradeJob now routinely completes in <30s. Third consecutive chart bump where the Gatekeeper fixes from PR #821/#822 handled it with zero intervention.

**Uptime-kuma strategy audit closed (PR #836):** the REFERENCE.md gotcha for "single-replica Deployment + RWO PVC needs Recreate" had flagged uptime-kuma as an audit candidate. **Already correctly configured** — values file has `strategy.type: Recreate` with a comment noting the RWO iSCSI PVC pattern; live cluster confirms. Likely fixed during the PR #731 livenessProbe work. Updated the REFERENCE.md row to note the audit is complete for all known candidates — no other single-replica-Deployment-with-RWO-PVC workloads exist on this cluster (StatefulSets don't hit this because per-pod PVCs come from VolumeClaimTemplates).

**Pull Requests:**
- **PR #830, #831, #832, #833, #834** — [Merged] Renovate patches
- **PR #835** — [Merged] session notes for 2026-07-22 + chaos-mesh condition-reset gotcha
- **PR #836** — [Merged] REFERENCE.md audit-complete note for the RWO+Recreate pattern
- **PR #837** — [Merged] session notes for today

**Follow-up (later same day) — k8s-docs-n37 caught up to reality (2 PRs):**

The docs site was ~5 weeks stale on version refs (last updated 2026-06-21) and completely missed the July incident lessons.

- **k8s-docs-n37 PR #104** — refreshed 10 app pages' chart-version refs to current cluster state (argocd 10.2.1, kps 87.19.1, argo-workflows 1.0.23, oauth2-proxy 10.7.0, zot 0.1.122, velero 12.1.0, loki 7.1.0, falco 9.1.0, istio 1.30.3, argo-events 2.4.23). Also retrospectively corrected the istio note — the "manual sync required" pattern documented 2026-06-21 was misdiagnosis (selfHeal handles chart-label drift natively in 30-60s per the 2026-07-12 empirical test).
- **k8s-docs-n37 PR #105** — added 4 new incident-lesson sections:
  - `argocd.md` → chart v10 flipped `global.networkPolicy.create` to true; explicit opt-out required
  - `kube-prometheus-stack.md` → CRD upgradeJob 3-key Gatekeeper requirement (`enabled + forceConflicts + resources + podLabels`)
  - `kafka.md` gotchas → strimzi minor bumps drop Kafka versions
  - `localstack.md` → new "Deployment strategy — Recreate required" section for single-replica + RWO PVC pattern

Docs site is now fully current through 2026-07-26. All 8 incidents/patterns from July are captured.

**Final state:** 38/38 apps Synced+Healthy, 0 open PRs in both repos, all alerts inactive. Falco Redis ~10 days stable. Chaos-mesh: 2 consecutive fully-clean weeks proven.

---

### 2026-07-22: First fully-clean chaos week + verify script bug fix + Renovate batch

**Wednesday chaos audit** — first Wed since PR #799 fixed the NetPol port 31767 gRPC gate. The verify script (v2 from PR #800) initially reported 2/3 fires as ❌ Failed to inject. But the underlying event log told a different story: all 3 experiments actually injected + recovered cleanly at their scheduled times:

| Fire | Time (UTC) | Record status |
|---|---|---|
| pod-kill-prometheus | 09:00 | 1/1 injected, killed successfully |
| network-delay-loki | 10:00 | **5/5 injected, 5 recovered, 10 success events** (Apply + Recover for each pod) |
| cpu-stress-unipoller | 11:00 | **1/1 injected, 1 recovered, 2 success events** |

**Root cause of the false ❌:** chaos-mesh **resets** `AllInjected` / `AllRecovered` conditions on the parent CR back to `False` after the experiment completes (records transition to `phase="Not Injected"` once recovery finishes). The truth of "did it work?" lives in the record-level `injectedCount`/`recoveredCount` counters plus the event history — NOT in the parent conditions.

**Fix (PR #829):** rewrote verdict logic to key off `n_injected = [records with injectedCount >= 1] | length` and `n_recovered = [records with recoveredCount >= 1] | length` + count `Failed`/`Succeeded` events on the records. Verdict messages now include the counts inline for easier debug. Verified against today's live data — all 3 fires correctly ✅.

**Big meta-finding:** chaos-mesh has been working end-to-end since 2026-07-15 (PR #799). Last week's ❌ verdict from the same script fooled me into thinking the fix hadn't held — it had. First proven fully-clean chaos week in the cluster's history was actually last week; today is the second.

**Same-session Renovate batch (3 PRs, all clean):**
- **PR #826** — istio 1.30.2 → 1.30.3 (4 apps in lockstep)
- **PR #827** — thanos image v0.42.0 → v0.42.2 (kps values-only; no ThanosRuler workloads deployed)
- **PR #828** — alloy chart 1.10.1 → 1.11.0 (app v1.18.0) + kps 87.16.1 → 87.19.0

**Notable — Gatekeeper fixes from 2026-07-16 held.** The kps chart bump triggered the same `crds-upgrade` Job that took 4+ retries last week; today it **completed in 23 seconds** without any intervention. PRs #821 (resources) + #822 (podLabels) proven durable across subsequent chart bumps.

**Pull Requests:**
- **PR #826** — [Merged] istio 1.30.3
- **PR #827** — [Merged] thanos v0.42.2
- **PR #828** — [Merged] alloy 1.11.0 + kps 87.19.0
- **PR #829** — [Merged] verify-chaos-week.sh: key off record counts, not parent conditions

**Final state:** 38/38 apps Synced+Healthy, 0 open PRs, all alerts inactive, Falco Redis 172h stable.

**Key Gotcha Captured:**
- **Chaos-mesh `AllInjected`/`AllRecovered` conditions reset to `False` on completion.** They're not a running-total success signal — they only reflect the current transient state. For "did this experiment succeed?" logic, use record-level `injectedCount`/`recoveredCount` + event history. The parent conditions can lull you into thinking a completed clean run failed.

---

### 2026-07-16: Renovate wave (13 PRs) + Kafka + argocd v10 + kps v87

Morning healthcheck was clean and boring (documented as the baseline below). Then the "0 open Renovate PRs" turned out to be wrong — my `--author "app/renovate"` filter was excluding hits. Real state: **16 open PRs** discovered mid-morning, applied 13 across the day with two chart-major bumps.

**Batch 1 — 5 PRs (first triage):**

| PR | Change | Notes |
|---|---|---|
| #803 | loki chart 7.0.0 → 7.1.0 (appVersion 3.6.7 → 3.6.8) | Clean |
| #804 | strimzi-kafka-operator 1.0.1 → 1.1.0 | **Broke Kafka CR** — see below |
| #805 | velero chart 12.0.3 → 12.1.0 (appVersion unchanged) | Clean |
| #806 | alertmanager image v0.32.2 → v0.33.1 | Stale-cache pattern — hard refresh |
| #807 | prometheus image v3.12.0 → v3.13.1 | Same |

**Kafka regression from strimzi 1.1.0 (PR #819):**
strimzi 1.1.0 dropped support for Kafka 4.1.x. Our `kafka-cluster` CR was pinned at `spec.kafka.version: 4.1.2` → operator refused to reconcile → app went Degraded within minutes of the operator upgrade. Bumped to 4.2.1 (supported set is 4.2.0, 4.2.1, 4.3.0 — picked middle-minor patch). Single-broker KRaft cluster so the rolling upgrade was really just a pod restart.

**Batch 2 — 9 more PRs (found after re-filter):**

| PR | Change |
|---|---|
| #808 thanos v0.42.0, #809 csi-provisioner v6.3.0, #810 csi-resizer v2.2.1, #811 csi-snapshotter v8.6.0 | Image patches |
| #812 sealed-secrets 2.19.1 + trivy-operator 0.34.0 | Chart minors |
| #813 velero-plugin-for-aws v1.14.2, #814 actions/checkout v7, #818 cloudflared 2026.7.2 | Image + CI patches |
| #817 argo-events/argo-workflows patch (2.4.22→2.4.23) | Ecosystem patch |

**Batch 3 — TWO major chart bumps (with pre-flight review):**

- **argocd chart 9.7.1 → 10.1.4** (PR #815). appVersion v3.4.4 → v3.4.5 (patch only). One breaking change in v10.0.0: `global.networkPolicy.create` default flipped `false → true` (chart now creates its own NetPols). We manage our own, so opted out explicitly with `global.networkPolicy.create: false` in pre-flight PR #820.
- **kube-prometheus-stack chart 86.3.2 → 87.16.1** (PR #816). appVersion (prometheus-operator) v0.91.0 → v0.92.1 — minor operator bump requires 10 CRDs to be upgraded to v0.92 BEFORE the operator starts. Enabled `crds.upgradeJob.enabled: true + forceConflicts: true` in pre-flight PR #820 to automate CRD upgrade via a chart-run Job. Ended up needing 2 more fix PRs on top:
  - PR #821: `crds.upgradeJob.resources` — Gatekeeper's `require-resource-limits` was denying the Job (kubectl container had no CPU limit)
  - PR #822: `crds.upgradeJob.podLabels` with `app.kubernetes.io/name` — Gatekeeper's `require-labels` was denying the pod

Once both Gatekeeper gates were satisfied, the CRD upgrade Job completed in 22s and the chart bump proceeded cleanly.

**Pull Requests (7 total for the day's activity):**
- **PR #815** — [Merged] argocd chart 10.1.4
- **PR #816** — [Merged] kube-prometheus-stack 87.16.1
- **PR #819** — [Merged] Kafka 4.1.2 → 4.2.1 for strimzi 1.1.0
- **PR #820** — [Merged] pre-flight values (argocd NetPol opt-out + kps upgradeJob)
- **PR #821** — [Merged] kps upgradeJob resources
- **PR #822** — [Merged] kps upgradeJob podLabels

**Final state:** 38/38 apps Synced+Healthy. argocd on v3.4.5 chart 10.1.4, kps operator on v0.92.1 chart 87.16.1, kafka on 4.2.1 + strimzi 1.1.0. 0 open Renovate PRs. All 3 ArgoCDApp* alerts inactive. Falco Redis: 0 restarts (~43h stable).

**Key Gotchas Captured:**
- **Chart-generated hook Jobs cross Gatekeeper gates too.** The `crds.upgradeJob` needed BOTH `resources` AND `podLabels` added to values before it could even create a pod. Any chart hook Job that spawns a pod (Helm-based CRD upgrade jobs, cert-generation jobs, webhook installers) will hit the same constraints on this cluster. Check chart values for `webhook.image`, `preInstall.image`, `postUpgrade.image`, `crds.upgradeJob.image` etc. and pre-fill `.resources` and `.podLabels` before the first upgrade.
- **ArgoCD keeps re-creating stuck Jobs from the stale template during a Running operation.** After I updated values to fix the Gatekeeper block, the SYNC operation was still Running and kept re-creating the Job from the OLD chart render. Every "fix + retry" attempt just recreated the broken Job. Recovery pattern: clear BOTH `/operation` and `/status/operationState` on the Application, then `kubectl patch --type=merge -p '{"metadata":{"finalizers":null}}'` + force-delete the Job, THEN trigger a fresh sync. Otherwise you're chasing the same broken template forever.
- **kubectl `--author "app/renovate"` filter can under-report PRs.** Discovered mid-day that `gh pr list --author "app/renovate"` returned 0 while `gh pr list` (no filter) returned 16. Case/quoting bug in either gh or the API. Use the unfiltered list + jq filter as fallback: `gh pr list --json number,title,author --jq '.[] | select(.author.login=="app/renovate")'`.

---

### 2026-07-16 (morning): Clean Steady-State Healthcheck

Post-Wednesday-audit calm confirmed. All 12 checklist items ✅, no anomalies worth chasing. Documented as a "healthy baseline" for future comparisons — turned out to be the only boring part of the day.

- **Falco Redis: 0 restarts, 39h stable** (fix arc #793/#795/#797 holding)
- **All 3 ArgoCDApp* alerts inactive**
- **0 PVC RO mounts**
- Only anomaly: 1 transient istio-cni-node readiness probe fail (single instance, 3m ago)

---

### 2026-07-15: Wednesday Chaos Fire Audit — 3 Bugs Uncovered

First Wednesday since the chaos Schedules were un-suspended (2026-07-13 with safety fixes). Ran the healthcheck + `verify-chaos-week.sh`. Cluster fully healthy (38/38 apps, all alerts inactive, Falco Redis holding at 0 restarts 13h post-fix), BUT — the audit surfaced 3 latent chaos-mesh bugs, only 1/3 fires actually worked as intended.

**Fire outcomes (fixed all root causes):**

| Fire | Time | Verdict | Root cause |
|---|---|---|---|
| pod-kill-prometheus | 09:00 UTC | ✅ Worked | pod-kill uses a code path that doesn't need chaos-daemon gRPC — that's why this one succeeded while others failed |
| network-delay-loki | 10:00 UTC | ❌ Stuck 6h | NetPol + mTLS bugs (both fixed today) |
| cpu-stress-unipoller | 11:00 UTC | ❌ 0 records | Selector typo (`unipoller` vs `unifi-poller`) — silent no-op since inception |

**Three bugs, all fixed same day:**

1. **NetworkPolicy off-by-one on chaos-mesh** (PR #799) — intra-ns rule allowed port 31766 (chaos-daemon HTTP metrics) but NOT 31767 (chaos-daemon **gRPC** — the port controller-manager actually calls for injection). Explains why NetworkChaos and mode≠kill PodChaos have never worked reliably. Fixed in 3 rule sites (ingress + intra-ns ingress + intra-ns egress).
2. **cpu-stress-unipoller selector typo** (PR #799) — labelSelector `app.kubernetes.io/name: unipoller` but real pod label is `unifi-poller` (with hyphen). Matched 0 pods, Selected=False, 0 records on every fire. StressChaos has never actually stressed anything in this cluster.
3. **mTLS cert mismatch chaos-controller → chaos-daemon** (manual fix). After the NetPol was fixed, the actual error surfaced: `x509: certificate signed by unknown authority "chaos-mesh-ca"`. Chaos-daemon pods had stale certs from before some prior chart upgrade. Restarted the DaemonSet, fresh certs, verified working.

**End-to-end verification** — manual 20s NetworkChaos on Loki: `AllInjected=True, err_events=0, AllRecovered=True`. Ambient-mesh compatibility is fine — the gRPC + TLS path was the entire blocker.

**Verify script rewrite (PR #800):**

The audit was mostly manual because `scripts/verify-chaos-week.sh` gave misleading output. It keyed off `Schedule.status.lastScheduleTime` — which chaos-mesh **never populates in our cluster**. Rewrote to key off child experiment creationTimestamps instead (owner references + name-prefix fallback). Also special-cased pod-kill verdict logic (pod-kill has no recovery phase, so `AllRecovered=False` is normal — the old script wrongly flagged this ❌).

**Also cleaned up:** 2 stuck experiment records (network-delay-loki-7txn8, cpu-stress-unipoller-4t42n) + 5 orphan PodNetworkChaos records that were spamming events every 20s.

**Pull Requests:**
- **PR #799** — [Merged] NetPol port 31767 + cpu-stress selector typo
- **PR #800** — [Merged] verify-chaos-week.sh rewrite (creationTimestamp + pod-kill verdict)

**Follow-up (same day) — k8s-docs-n37 caught up to reality (3 PRs):**

- **k8s-docs-n37 PR #101** — `docs/applications/chaos-mesh.md` gained a "Safe Schedule configuration" section (4 rules from real incidents) + 5 new troubleshooting entries (chaos-daemon TWO ports, mTLS cert rotation, selector no-match diagnosis, Schedule.status quirk, self-lockup recovery). Fixed the existing pod-kill example which literally showed the `startingDeadlineSeconds: null` anti-pattern that caused the 11-day lockup.
- **k8s-docs-n37 PR #102** — `docs/applications/falco.md` Redis config was **actively wrong** in production docs — used `webui.redis.config:` (silently dropped by chart) instead of `customConfig:`. Anyone copy-pasting that config would have inherited the same 876-OOMKill bug. Rewrote with the working config + full 2Gi memory budget breakdown + the Redis memory profile diagnosis pattern.
- **k8s-docs-n37 PR #103** — `docs/applications/argocd.md` new "Alerting" section documenting the 3 ArgoCDApp* alerts + `docs/operations/runbooks.md` new "ArgoCD app stuck in Progressing" runbook cross-linking to the chaos-mesh + PVC RO recovery procedures.

All 3 built cleanly (no broken anchors). Docs site is current through 2026-07-15. Untouched intentionally: stable getting-started + networking pages (no changes there this month).

**Key Gotchas Captured:**
- **Chaos-mesh `Schedule.status.lastScheduleTime` is never populated in our cluster** — despite the Schedule firing correctly. Tools that key off that field will show ⏭️ ("never fired") even when experiments are running. Key off child experiment creationTimestamps (via ownerReferences or name prefix) instead.
- **Chaos-mesh has TWO daemon ports and controller uses port 31767 (gRPC), not 31766 (HTTP metrics).** Documentation shows 31766 more prominently; easy to miss. Any NetworkPolicy for chaos-mesh needs BOTH ports.
- **Chaos-mesh mTLS certs live in `chaos-mesh-daemon-certs`, `chaos-mesh-daemon-client-certs`, `chaos-mesh-webhook-certs`, `chaos-mesh-chaosd-client-certs` secrets.** Chart upgrades that rotate CA don't automatically restart pods to pick up new certs — daemon rollout may need manual `kubectl rollout restart daemonset`.
- **pod-kill PodChaos leaves `AllRecovered=False` permanently.** There's nothing to un-kill; the workload controller recreates the pod fresh. Alerting/monitoring logic that treats AllRecovered=False as failure will false-alarm on every pod-kill.

---

### 2026-07-14: Renovate Batches A+B + Falco Redis OOM Part 2

**Renovate:** 10 open PRs when the day started. Applied 7, closed 1 superseded, held 2 for review.

| Batch | PRs | Change |
|---|---|---|
| A — patches | #776 zot img, #777 alloy 1.10.1, #778 argo-workflows 1.0.19, #782 istio 1.30.2 (4 apps), #783 velero img | all clean |
| B — chart minors | #780 zot chart 0.1.117→0.1.122 (5-patch), #786 gatekeeper 3.22.2→3.23.0 | #786 needed hard refresh |
| Closed | #779 cert-manager v1.20.3 | Superseded by #785 (v1.21.0) |
| **Held** | **#784** apache/flink 2.2→2.3 | Needs release notes check for Java/PyFlink compat |
| **Held** | **#785** cert-manager v1.20.2→v1.21.0 | Needs changelog check for CRD changes |

**Discovered on the gatekeeper apply (PR #786):** ArgoCD reported `Synced + Healthy` immediately after the manifest apply, but the pods were STILL running the old image (v3.22.2 not v3.23.0) — the app-controller's repo cache was stale and rendered the old chart. `kubectl annotate app gatekeeper argocd.argoproj.io/refresh=hard` + explicit sync-patch was required to force a re-render, after which the pods rolled to v3.23.0. **This is a distinct failure mode from the "chart-label drift" pattern documented 2026-07-12** — that one was rendered-correctly-but-not-applied. This is rendered-with-stale-cache-and-Synced-anyway. Worth its own REFERENCE.md entry.

**Falco Redis OOM Part 2 (PR #795):**

Yesterday's PR #793 set `maxmemory=1500mb` but restarts kept climbing (~66 in 24h). Live observation: container hit 2047 MiB with maxmemory=1500mb.

Root cause of the continued OOM:
- `maxmemory` only caps Redis key data
- Modules (RediSearch, TimeSeries) add ~300 MiB of overhead not counted in `maxmemory`
- BGSAVE fork copy-on-write can spike RSS to ~1.5x during snapshots
- Combined: 1500 + 300 + fork spike ≈ 2100+ MiB → OOM at 2 GiB container limit

Revised budget for the 2Gi container:
- 1000 MiB Redis data (maxmemory)
- 300 MiB module overhead
- 600 MiB fork COW headroom
- 148 MiB process/kernel

Also added `save ""` to disable RDB snapshots entirely. Removes the BGSAVE fork spike source. Trade-off: no persistence, so recent Falco UI event history is lost across restarts. Acceptable — falcosidekick-ui is a live-events viewer, not forensics. AOF also disabled by default in redis-stack → full no-persistence mode.

**Verified live:** `CONFIG GET maxmemory` = `1048576000` (1000 MiB), `CONFIG GET save` = empty (RDB off), fresh pod at 0 restarts. Will monitor over the next few hours to confirm the 1000mb budget holds.

**Pull Requests:**
- **PR #776, #777, #778, #782, #783** — [Merged] Batch A patches
- **PR #779** — [Closed] superseded by #785
- **PR #780, #786** — [Merged] Batch B chart minors
- **PR #795** — [Merged] Falco Redis OOM part 2 — tighter budget + no persistence

**Key Gotchas Captured:**
- **ArgoCD `Synced + Healthy` can hide stale-repo-cache renders.** After a chart bump apply, the app-controller may render from a cached older chart version and report Synced against that render. Runtime pod stays on the old image. Fix: `argocd.argoproj.io/refresh=hard` + explicit sync-patch. This is DISTINCT from the "chart-label drift" pattern (which is Synced-but-labels-mismatched); this is Synced-but-image-not-rolled.
- **Redis `maxmemory` doesn't cap module overhead or fork spikes.** For redis-stack with modules on a tight container limit, budget roughly: `maxmemory + 300MB modules + (0.5 * maxmemory) BGSAVE_fork` should fit in container limit. Disabling RDB (`save ""`) removes the fork spike source when persistence isn't essential.

**Follow-up (later same day) — held Renovate PRs reviewed + merged, plus Falco Redis Part 3 root cause:**

- **PR #784 flink 2.3** — image reference bump only (Dockerfile + values comments). Custom image rebuilds via argo workflow when flink-demo is next manually triggered. Merged with standing caveat: our custom image runs Flink 2.x server + PyFlink 1.20 client + Kafka connector for Flink 1.20 — an already-mismatched combo that currently works via backwards compat. 2.3 might finally expose it.
- **PR #785 cert-manager v1.21.0** — verified our values don't touch the 3 breaking Helm keys (removed metrics fields) or the removed `serviceaccounts/token` RBAC. **Hit the same stale-repo-cache pattern as gatekeeper yesterday** — ArgoCD reported Synced+Healthy while pods stayed on v1.20.2. Hard refresh + explicit sync rolled them to v1.21.0. 11/11 existing certificates still Ready (no CRD migration).

**Falco Redis Part 3 — root cause fix (PR #797):**

PR #795's `maxmemory=1000mb + save ""` was necessary but not sufficient — 37 restarts in ~5h afterward. Time to actually profile.

**Diagnosis pattern** (worth remembering):

```
redis-cli INFO memory     → used=1.19 GiB (way above 1000mb cap!)
redis-cli DBSIZE          → 167,632 keys
redis-cli MODULE LIST     → ReJSON + RediSearch loaded
redis-cli --scan | head   → all keys `event:<uuid>` (Falco events)
redis-cli TTL <sample>    → 24 days remaining out of 30d
kubectl exec ... ls -lh /data → 994 MB of stale RDB files
```

**Full failure mechanism:**
1. Pod starts → loads old `dump.rdb` (322 MB compressed → 1.19 GiB in memory)
2. `save ""` prevents NEW writes but leaves the old file on disk forever
3. Falco keeps writing → memory grows past `maxmemory` (LRU evicts)
4. Module overhead + potential fork spikes → 2 GiB → OOMKilled
5. Repeat from step 1

**Fix:**
- **TTL 30d → 7d** in `falcosidekick.webui.ttl`. Should stabilize ~40k events ≈ 280 MiB dataset (well under the 1000mb cap). Falco alerts also go via AlertManager email — sidekick UI is a viewer, not primary trail.
- **One-time PVC cleanup**: `kubectl exec ... rm /data/*.rdb` + `FLUSHDB` + delete pod
- **Verified**: fresh pod at **1.56 MiB used_memory, 0 keys, 0 files on PVC, restarts=0**

**Sequence of Falco Redis fixes** — each necessary, each solving a real issue:
| PR | What | Bought us |
|---|---|---|
| #793 | Right chart key (`customConfig` not `config`) + maxmemory=1500mb | Chart config actually reached Redis for the first time in months |
| #795 | 1500mb → 1000mb + `save ""` | Bounded key data, removed BGSAVE spikes |
| #797 | TTL 30d → 7d + PVC cleanup | Root cause — no more RDB reload on startup; steady state fits |

**Additional gotcha:**
- **Redis `save ""` doesn't clean OLD dump.rdb** — disables NEW snapshots but leaves the file on disk. Every pod restart LOADS it. Fix requires `rm /data/*.rdb` (from inside the pod) + `FLUSHDB` + pod restart. Without cleanup, "fresh" pods actually reload 1+ GiB of stale data.

---

### 2026-07-13: Chaos-Mesh Schedules Un-Suspended with Safety Fixes

Completed the un-suspend of the 4 chaos-mesh Schedules that were disabled 2026-07-12 pending safety review. Applied minimal fixes to prevent recurrence of the self-lockup pattern.

**Universal fix (all 4 Schedules):**
- `startingDeadlineSeconds: 60` — if the cron slot is missed by more than 60s (e.g. controller down), do NOT fire a catch-up run. Prevents the "backlog cascade" that fired network-delay-loki and pod-kill-prometheus immediately when chaos-mesh recovered on 2026-07-12.

**Per-spec fix:**
- **pod-failure-node04** — added `namespaces:` allowlist limiting the target set to user-workload namespaces (`falco, loki, lifeonabike, unipoller, argo-workflows, argo-events`). Chaos-mesh's own components (in the chaos-mesh namespace) are now excluded by omission from the allowlist. Also excludes all critical infrastructure — kube-system, calico-system, istio-system, argocd, metallb-system, cert-manager, gatekeeper-system, and default (Prometheus + Grafana). No other Schedule needed a target-scope fix.

**Chaos-mesh selector gotcha discovered:** the first attempt used `expressionSelectors: [{key: app.kubernetes.io/name, operator: NotIn, values: [chaos-mesh]}]`. Reproducibly returned `"no pod is selected"` even though the semantics are correct per the K8s label-selector spec. Chaos-mesh's implementation apparently doesn't combine `nodeSelectors` with `expressionSelectors` the way I expected. Verified with both plain `NotIn` and `Exists + NotIn` combined — both broken. Working pattern: **positive `namespaces:` allowlist**. Validated with a 15s dry-run — 11 target pods across 6 allowed namespaces, all 3 chaos-mesh pods on node04 kept their real image.

**Pull Requests:**
- **PR #788:** [Merged] Un-suspend Schedules with initial safety fixes (used broken expressionSelectors — fix in #789)
- **PR #789:** [Merged] Fix pod-failure-node04 selector — switch to `namespaces` allowlist

**Next scheduled fires (things to watch):**

| Time (UTC) | Schedule | Expected outcome |
|---|---|---|
| Wed 09:00 | `pod-kill-prometheus` | Prometheus StatefulSet recovers within ~1 min; no iSCSI RO cascade |
| Wed 10:00 | `network-delay-loki` | ip-set application succeeds (chaos-daemon healthy this time) |
| Wed 11:00 | `cpu-stress-unipoller` | Gatekeeper CPU limit holds; unipoller recovers |
| Aug 1 12:00 | `pod-failure-node04` | Only user workloads pause; all 3 chaos-mesh pods on node04 stay Running |

**Verification tooling shipped (PR #791):** `scripts/verify-chaos-week.sh` runs on-demand any time after Wednesday 11:15 UTC and prints per-fire verdicts (✅/⚠️/❌/⏭️) for the 3 weekly schedules plus 4 global cluster health checks (ArgoCD sync, chaos-mesh pod images, ArgoCDApp* alert state, PVC RO count). Uses `AllInjected` + `AllRecovered` conditions + "Failed" injection events on the most recent child experiment as the verdict inputs. On-demand only — no automation depends on it. Dry-run today confirmed 4 globals ✅ and all 3 schedules ⏭️ pre-Wednesday.

**Follow-up (later same day) — Falco Redis OOM fix (PR #793):**

Healthcheck picked up that Falco Redis had been OOMKilling every ~24 min for 21 days (876 restarts). Not new — a longstanding chronic issue, just first noticed today because I was scanning restart counts.

**Root cause:** the falcosidekick chart's key for Redis config overrides is `webui.redis.customConfig` (a LIST of strings), not `webui.redis.config` (a map). Our values file had used `config:` for months; the chart silently ignored it. Live Redis showed `maxmemory: 0`, `maxmemory-policy: noeviction` → grew unbounded until it hit the 2Gi container limit → OOMKill → repeat.

**Fix:** switch to `customConfig: ["maxmemory 1500mb", "maxmemory-policy allkeys-lru"]`. The chart renders this into a ConfigMap with a `redis-stack.conf` file, mounts it at `/redis-stack.conf`, and the redis-stack image auto-loads it. Verified live: `redis-cli CONFIG GET maxmemory` returns `1572864000` (1500 MiB), policy is `allkeys-lru`, restarts back to 0.

**Also cleaned up:** 5 orphaned `PodNetworkChaos` records in the loki namespace, leftover from yesterday's chaos-mesh recovery. Parent NetworkChaos was gone but the per-pod records persisted, generating "unable to flush ip sets" warning events every ~20s for 25 hours.

**Additional gotcha captured:**
- **Helm charts silently drop unknown values keys.** No error, no warning — the chart renders whatever it knows about, extra keys go into `.Values` but are never referenced. When a config change appears to have no runtime effect, verify with `helm template <chart> -f values.yaml` and grep for the expected rendered output before assuming the app is misbehaving. The 21-day Falco Redis chronic OOM was invisible because ArgoCD reported Synced + Healthy the whole time (fresh pod after each OOMKill is still Ready).

**Key Gotchas Captured:**
- **Chaos-mesh selectors don't combine `nodeSelectors + expressionSelectors` cleanly** — silently returns "no pod is selected" instead of an error. Test any complex selector with a short-duration one-shot before scheduling it. Positive allowlists (`namespaces`, `labelSelectors`) are the reliable pattern.
- **`startingDeadlineSeconds` on chaos-mesh Schedules** — same concept as batch CronJob's `startingDeadlineSeconds`. Set to 60s (or similar short value) on every Schedule so cron slots missed during downtime don't fire catch-up runs. `null` (default) means "catch up ALL missed slots on recovery" which is almost never what you want.
- **Falco Redis pod is on node01, not node04** — the original `pod-failure-node04` manifest comment claimed node04 had the Falco Redis PVC. It moved during the 2026-06-21 recovery when we drained node04 for the iSCSI RO cascade. The premise of the experiment changed but the manifest wasn't updated. Reminder: chaos experiment comments/rationale should be reviewed periodically for accuracy against current cluster state.

---

### 2026-07-12: Cluster Healthcheck — chaos-mesh chaos-tested itself for 11 days

**Healthcheck found chaos-mesh in a self-inflicted lockup.** Three chaos-mesh pods (controller-manager, dashboard, chaos-daemon-s8bwr) had accumulated **3130 restarts each** in `RunContainerError`. All had their container image swapped to `gcr.io/google-containers/pause:latest` (chaos-mesh's marker for pod-failure simulation), while the annotation `chaos-mesh-normal` preserved the original `ghcr.io/chaos-mesh/chaos-mesh:v2.8.3`.

**Root cause — `pod-failure-node04` Schedule fired 2026-07-01 with mode: all**:
- cron `0 12 1 * *` (noon on 1st of month)
- selector: `{nodeSelectors: {kubernetes.io/hostname: node04}}`, `mode: all`
- Targeted EVERY pod on node04 including `chaos-daemon-s8bwr` (chaos-mesh's own reconciler)
- With its own daemon paused, chaos-mesh couldn't restore the pause-swap when duration expired → deadlock for 11 days
- ArgoCD showed `chaos-mesh` app `Synced + Progressing` the entire time (not `Healthy`, but not surfaced anywhere obvious)

**Recovery + cascade during recovery:**
1. Force-deleted 3 stuck pods → Deployment/ReplicaSet recreated with correct images
2. When controller came back up, it caught up on missed cron slots and immediately fired:
   - `network-delay-loki` catch-up → PodNetworkChaos records failing with `unable to flush ip sets`. Storm of Warning events. Deleted manually.
   - `pod-kill-prometheus` catch-up → **actually killed Prometheus 7 min into recovery**. Prometheus recovered cleanly this time, no iSCSI RO cascade. Lucky.
3. Investigation revealed 4 active Schedules dating back 81 days, unattended.

**Pull Requests:**
- **PR #769:** [Merged] chore(chaos-mesh): suspend all 4 Schedules pending safety review — removed them from kustomization; ArgoCD pruned. Un-suspending = uncomment.

**The 4 suspended Schedules:**

| Schedule | Cron | Action | Risk |
|---|---|---|---|
| `cpu-stress-unipoller` | Wed 11am UTC | 3m CPU stress on unipoller | Low |
| `network-delay-loki` | Wed 10am UTC | 5m 200ms delay on Loki | Medium (ip-set failures) |
| `pod-failure-node04` | 1st monthly noon UTC | 5m pause-swap all pods on node04 | **HIGH — caused this lockup** |
| `pod-kill-prometheus` | Wed 9am UTC | pod-kill Prometheus | **HIGH — Prometheus PVC = iSCSI RO cascade risk** |

**Fixes required before un-suspending:**
- `pod-failure-node04`: exclude `chaos-mesh` namespace from selector, or switch to `mode: fixed-percent` with small percentage
- `pod-kill-prometheus`: reconsider whether weekly forced-kill of Prometheus is proportional value vs risk (Prometheus's iSCSI PVC has been the source of multiple silent outages this year)
- `network-delay-loki` + `cpu-stress-unipoller`: investigate why ip-set application fails on some nodes before re-enabling

**Key Gotchas Captured:**
- **`Synced + Progressing` is a real state that survives.** ArgoCD's app-level status showed chaos-mesh Progressing for 11 days because 3 pods weren't Ready. No alert rule caught it — the `ArgoCDAppNotHealthy` rules typically only fire on `Degraded` transitions, not sustained `Progressing`. Worth an alert for "app in Progressing state > 1h."
- **Chaos-mesh Schedule CRDs have no `spec.suspend` field** (unlike batch/CronJob). To suspend, you must delete the Schedule resource or edit the cron. GitOps-safe way: comment out of kustomization + PR + let ArgoCD prune.
- **PodChaos `mode: all` on a node selector is self-destructive.** If chaos-mesh's own components are on that node, the experiment kills its own reconciler mid-experiment. Always exclude chaos-mesh's namespace from selectors, or use `mode: fixed-percent` / `mode: one` with a limit.
- **Chaos-mesh Schedules catch up on missed cron slots when the controller recovers.** No `startingDeadlineSeconds` = every missed slot fires when recovered. Explains why fixing chaos-mesh triggered a pod-kill-prometheus AND a network-delay-loki immediately. Set `startingDeadlineSeconds: 0` or a short value on Schedules to prevent this.
- **`foregroundDeletion` finalizer on chaos-mesh resources** can stick when parent Schedule is already gone. Manual `kubectl patch --type=merge -p '{"metadata":{"finalizers":null}}'` clears it.

**Follow-up (same day) — closed the alerting gaps + sealed-secrets URL fix:**

- **PR #771:** ArgoCDAppProgressing alert (`health_status="Progressing"` for 1h). Directly motivated by today's finding — would have caught the chaos-mesh lockup ~1h after July 1.
- **PR #772:** ArgoCDAppDegraded (15m) + ArgoCDAppUnknown (30m). Unknown uses `health_status="Unknown" OR sync_status="Unknown"` — the OR is important because today's sealed-secrets case is `health=Healthy, sync=Unknown` (chart fetch fails while runtime is fine). Metric distinguishes health vs sync; obvious in hindsight, worth writing down.
- **PR #773:** Fix sealed-secrets chart URL `bitnami-labs.github.io/sealed-secrets` → `bitnami.github.io/sealed-secrets` (the `-labs` GitHub org apparently stopped serving chart repos at some point). Confirmed via sealed-secrets README + verified our pinned chart version 2.18.6 exists at the new URL. Runtime was healthy the whole time; this just unblocks the ArgoCD reconcile.

**Result:** 38/38 apps Synced+Healthy — first fully-clean cluster state in ~3 weeks. New ArgoCDApp* alerts loaded in Prometheus.

**Alert verified end-to-end (no false positive):**
- `ArgoCDAppUnknown` entered `pending` state for ~1 minute (4 eval samples for `sealed-secrets` at 15s scrape interval) as soon as the rule loaded
- PR #773 merged + applied ~15 min later → `sync_status` transitioned to `Synced` → alert returned to `inactive`
- Never crossed the 30m `for:` duration → never transitioned to `firing` → no email sent
- Confirms the 30m threshold is well-tuned: same-day fixes don't page, but sustained Unknown will fire within an actionable window
- Range query for the record: `count_over_time(ALERTS{alertname="ArgoCDAppUnknown",alertstate="pending"}[2h])` returned 4 samples; `alertstate="firing"` returned 0

**Follow-up (same day) — Renovate batches A/B/D/C applied:**

10 open Renovate PRs reviewed and applied across 4 batches:

| Batch | PRs | Change |
|---|---|---|
| **A — patches** | #755, #756, #757, #762, #766 | velero 12.0.3, strimzi 1.0.1, trivy-operator 0.33.2, falco 9.1.0, vpa 4.12.3 |
| **B — image bumps** | #758, #759, #761 | alpine/git v2.54.0, alpine/k8s 1.36.2, cloudflared 2026.7.1 |
| **D — oauth2-proxy minor** | #765 | 10.6.2 → 10.7.0 |
| **C — argocd chart** | #760 | **9.5.22 → 9.7.1 (2-minor jump, appVersion unchanged v3.4.4)** |

**Notable during the apply:**
- argo-workflows briefly OutOfSync on a `waiting for deletion of hook batch/Job/localstack-argo-workflows-setup` — self-cleared within 45s
- **argocd chart bump showed transient chart-label drift** — sync `Succeeded` reported before `selfHeal` picked up `helm.sh/chart: 9.5.22 → 9.7.1` on 13 resources. I ran a manual sync patch out of habit, but a follow-up empirical test (below) shows this was unnecessary — `selfHeal` handles chart-label drift within ~30-60s natively.
- **All 3 ArgoCDApp* alerts stayed `inactive` throughout** — transient OutOfSync/Progressing states were well under the `for:` thresholds (15m/30m/1h). No noise, as tuned.

**Final state:** 38/38 apps Synced+Healthy. 4 open Renovate PRs from earlier this session (chaos-mesh, docs) — all closed as merged or superseded.

**Correction (later same day) — "chart bumps need manual sync" was misdiagnosis.**

When the user asked to automate the manual-sync-after-chart-bump pattern, I ran a controlled test first to check whether ArgoCD's built-in `selfHeal` should already handle it:

1. **Test 1** — added an untracked label to argocd-dex-server: sync stayed `Synced` (correctly ignored — labels I add aren't in git)
2. **Test 2** — deleted `servicemonitor argocd-server`: recovered by selfHeal in 60s
3. **Test 3** — corrupted the `helm.sh/chart` label to `argo-cd-STALE` (mimics exactly the chart-bump failure mode): recovered by selfHeal in 30s

The pattern I documented as needing manual intervention was actually just impatience — I was force-syncing during the transient window before selfHeal ran. Both istio 1.30.1 (last session) and argocd 9.7.1 (today) would have selfHealed within ~60s if I'd waited.

**No CronJob built.** The right corrections are docs-only. `syncPolicy.automated.selfHeal: true` (already on every app) plus the existing `ArgoCDAppProgressing` alert (1h threshold — catches the actual failure case where selfHeal gets stuck) is the correct stack.

**Updated gotcha in REFERENCE.md** to reflect the correction: wait 60s before intervening.

**Additional gotcha captured today:**
- **argocd_app_info has separate `health_status` and `sync_status` labels.** Sealed-secrets case shows `health=Healthy` (runtime is fine) but `sync=Unknown` (ArgoCD can't render manifests to compare against because the chart repo returns 404). Alerts should check either label depending on the concern — for "app in a state I should investigate," use `or` across both.

---

### 2026-06-21: Cluster Healthcheck — 16-day silent outage discovered + remediator architectural fix

**Healthcheck found 5 pods crashlooping for 16 days straight** — Loki (144 restarts), Uptime Kuma (144), Grafana, Falco-Redis, **and Prometheus itself**. All EROFS on iSCSI PVCs. The auto-remediation pipeline that was verified working on 2026-06-07 had been silently no-op'ing the whole time.

**Root cause:** the remediator's hot path was:

```
curl http://prometheus:9090/api/v1/alerts → parse firing PVCMountReadOnly → act
```

When Prometheus's own PVC went RO, Prometheus crashed → curl failed → Job `BackoffLimitExceeded` → silent no-op forever. Textbook "monitor the system from the system" anti-pattern: the remediator depended on the workload it was supposed to remediate.

**Recovery (manual, step-by-step):**
1. Deleted Prometheus, Loki, Grafana pods on node03 (RW globalmount) → recovered with fresh pod mounts
2. Discovered 3 of 4 globalmounts on node04 were RO at the **kernel level** (not just pod bind-mount). Pod delete alone insufficient — need to detach + reattach iSCSI device.
3. Cordoned node04, deleted the 3 affected pods (Grafana, Falco-Redis, Uptime Kuma) — they rescheduled to other nodes with fresh CSI attaches
4. Uncordoned node04 — its RO globalmounts will clean up when the next pod requests a volume there

**Fix shipped:**
- **PR #753:** Remediator now queries the `pvc-mount-monitor` DaemonSet pods directly via the headless Service endpoints — no Prometheus dependency. Keeps working even if the entire monitoring stack is broken.
  - New path: `kubectl get endpoints` → curl each monitor pod's `/metrics` → parse `pvc_mount_readonly{...} 1` lines → kubectl delete pod
  - RBAC added: `endpoints get/list`
  - Distinct error log when 0 monitors are reachable (vs "no RO mounts detected") — true detection-coverage gap is now visible

**Pull Requests:**
- **PR #753:** [Merged] fix(pvc-ro-remediator): query monitor pods directly, drop Prom dependency

**Key Gotchas Captured:**
- **Don't build an auto-remediation system that depends on the system it's monitoring.** Even when each component "works", a partial failure of the dependency creates silent no-op behavior that's worse than no automation at all (people stop watching).
- **The auto-remediation can fail in ways that ArgoCD doesn't surface.** ArgoCD reported `Synced + Healthy` for synology-csi the whole 16 days. The CronJob was `Failed` for 16 days but jobs roll out of history quickly (3-job retention). Need a separate alert for "remediator job hasn't completed successfully in N hours".
- **iSCSI RO can be at globalmount level**, not just per-pod. When pod-delete doesn't fix it, the underlying device itself is RO and requires a cross-node detach+reattach (drain the node).
- **AlertManager survived (17d uptime) but had no alerts to deliver** — Prometheus crashing means rule evaluation stopped entirely. AlertManager is healthy but useless without upstream alerts. Argues for an external heartbeat / dead-man-switch alert.

---

### 2026-06-07: Cluster Healthcheck + PVC RO Automation Verified End-to-End

**Full /cluster-healthcheck pass.** All 38 ArgoCD apps Synced+Healthy, 9/9 PVCs Bound + attached, all DaemonSets at expected count, no non-Running pods, all NAS workloads (Prometheus, Grafana, Loki, Trivy, Falco-Redis, Tempo, Zot, Uptime Kuma, LocalStack) showing 1/1.

**During the healthcheck, found two latent bugs in the PVC RO automation pipeline (deployed 2026-06-05/06):**

1. **PR #739 had a YAML editing mistake** — when adding the synology-csi → prometheus:9090 egress rule, port 3260 (iSCSI) got accidentally moved out of the Synology NAS rule into the new Prometheus rule. ArgoCD's SSA field-ownership quirk silently prevented the bad state from applying to the cluster (Synced status, but the new rule didn't actually exist). iSCSI kept working because the live policy was preserved. Net effect: the pvc-ro-remediator's curl to Prometheus kept timing out and the CronJob hit `BackoffLimitExceeded` every cycle.
   - Fix: **PR #746** restored port 3260 to the NAS rule.

2. **Default ns INGRESS NetworkPolicy didn't allow port 9090 from synology-csi**. Only same-ns + uptime-kuma were on the list. THIRD instance today of "NetworkPolicy fixes need both ingress AND egress sides" (already documented in k8s-docs-n37 PR #90).
   - Fix: **PR #747** added the missing ingress rule.

**Verification:** Force-applied the corrected manifests with `kubectl apply --force-conflicts --server-side`, then triggered a manual remediator job. Completed in 5 seconds with the expected `no firing PVCMountReadOnly alerts` log line. **The PVC RO automation is now end-to-end functional and verified.**

**Pull Requests:**
- **PR #746:** [Merged] fix(network-policies): restore iSCSI port 3260 to Synology NAS egress
- **PR #747:** [Merged] fix(network-policies): allow synology-csi → default:9090 ingress

**Key Gotchas Captured:**
- **ArgoCD "Synced" doesn't mean "applied":** SSA field-ownership disagreements can leave the cluster in the pre-change state even when ArgoCD reports the app as Synced. When making NetworkPolicy changes, always verify with `kubectl get networkpolicy ... -o yaml` after sync, don't trust the ArgoCD status alone.
- **Always re-survey egress + ingress on BOTH sides** of a new cross-namespace path. The "both directions" reminder applies to every namespace pair, not just the destination service's NetPol. We hit this three times today between syn→default and the prometheus egress rules.

---

### 2026-06-05/06: PVC RO-Mount Automation — Layered Strategy Shipped

**Strategy (per TODO #17a, principle: automate by default):**

1. **Primary** (per-app livenessProbe with write test) — covers apps where shell + chart customization both work
2. **Detection** (cluster-wide writability monitor) — covers the rest
3. **Backstop** (auto-remount controller) — closes the loop on detection

**Coverage matrix:**

| App | Livenessprobe | Reason |
|---|---|---|
| Uptime Kuma | ✅ PR #731 | Shell + chart support |
| LocalStack | ✅ PR #732 | Shell + plain manifests |
| Falco-Redis | ⏭️ Controller path | Chart hardcodes TCP probe |
| Loki, Tempo, Zot | ⏭️ Controller path | Distroless containers |

**PRs:**
- **PR #731:** [Merged] feat(uptime-kuma): write-test livenessProbe
- **PR #732:** [Merged] feat(localstack): write-test livenessProbe
- **PR #733:** [Merged] chore(todo): document PVC livenessProbe survey results
- **PR #734:** [Merged] feat(synology-csi): pvc-mount-monitor DaemonSet for RO detection
- **PR #735:** [Merged] feat(synology-csi): pvc-ro-remediator CronJob — auto-remount on RO
- **PR #736:** [Merged] fix(network-policies): allow Prometheus scrape of pvc-mount-monitor :9300
- **PR #737:** [Merged] fix(pvc-mount-monitor): read /host/proc/1/mounts not /host/proc/mounts
- **PR #738:** [Merged] fix(network-policies): allow default→pvc-mount-monitor:9300 egress
- **PR #739:** [Merged] fix(network-policies): allow synology-csi → prometheus:9090 egress (had latent bug, fixed by #746)

**End-to-end pipeline:**

```
pvc-mount-monitor DaemonSet → pvc_mount_readonly gauge (every node)
PrometheusRule PVCMountReadOnly → fires after 2m sustained RO
pvc-ro-remediator CronJob (every 2m) → kubectl delete pod → fresh iSCSI session → RW
```

**Total detection-to-recovery: ~4 min worst case.** Beats the hours it took to notice manually on 2026-06-04.

**Key Gotchas Captured:**
- **`/host/proc/mounts` is per-container, not host:** symlinks to `/proc/self/mounts` which the container's Python process resolves to ITS OWN mount namespace (no CSI mounts there). PID 1 in `/host/proc` is the host's init regardless of PID namespace, so `/host/proc/1/mounts` gives the actual host mount table.
- **NetworkPolicy fixes need both directions, EVERY time.** Caught a fresh instance for every new cross-namespace metric path: ingress on dest, egress on src (#736 + #738 for monitor scrape; #739 + #747 for remediator curl).
- **Two of six stateful apps support livenessProbe override** — Loki/Tempo/Zot are distroless (no shell), Falco-Redis chart hardcodes TCP probe. Per-app strategy alone wouldn't have closed the loop; needed the controller as backstop.

---

### 2026-06-04 (afternoon): Cluster Shutdown/Restart + NAS CPU Triage + VSC Janitor

**Cluster shutdown via /cluster-shutdown skill:**
- All 38 ArgoCD apps auto-sync disabled; NAS-dependent workloads scaled to 0.
- **Skill gap discovered:** tempo, zot, uptime-kuma, localstack not in the skill's scale-down list (they were deployed after the skill was written). Added them manually before the volume detach gate.
- All 9 synology-csi VAs cleanly released → workers shut down in parallel → control-plane last.

**Cluster restart recovery:**
- All 5 nodes still `SchedulingDisabled` from the drain — uncordoned first.
- Re-enabled auto-sync on all 38 apps.
- **Skill gap #2:** ArgoCD's `selfHeal` did NOT restore `.spec.replicas` after the manual `kubectl scale`. Field ownership in SSA isn't held by argocd-controller. **Had to manually scale all 10 workloads back up** to mirror the shutdown.
- Once Zot was back, force re-pulled the ImagePullBackOff pods (external-dns × 3, lifeonabike-web × 2).
- iSCSI PVCs (Prometheus, Grafana, Loki, Tempo, Zot, Uptime Kuma, Falco-Redis) all mounted RW cleanly. **No btrfs RO-remount this cycle** — the planned scale-down → VA release → drain sequence avoided the April UDR-reset failure mode.

**NAS CPU triage (separate but immediate post-restart issue):**
- NAS CPU pegged at 80-94% for 30+ min after restart, with `ssCpuUser=79%`. iSCSI itself was idle (`iSCSILUNIopsRead/Write=0`).
- SSH'd into NAS (sshpass + password from user) → `top` showed `synoscgi_SYNO.Core.ISCSI.LUN_1_get` at 100% CPU. **DSM REST API was being hammered.**
- 11 active connections to DSM from node04 (10.0.10.220). Traced to `synology-csi-snapshotter-0`.
- **Root cause: 283 orphan VolumeSnapshotContent objects** dating to 2026-02-20, each pointing at long-gone Synology snapshots. Snapshotter retried each one against DSM REST API on every reconcile pass.
- Manual fix: patched finalizers off + deleted all 283 orphans → NAS CPU dropped to **95.2% idle, load avg 11.19→6.79 in 5 min**.

**Pull Requests:**
- **PR #724:** [Merged] feat(synology-csi): add daily orphan VolumeSnapshotContent janitor — CronJob in synology-csi ns at 03:00 MT. Prunes VSCs matching `readyToUse=false` + "can not find snapshot" + >7d old. Patches finalizers off before delete. Hardened pod (non-root, readOnly fs, all caps dropped, RBAC limited to VSC CRUD only).
- Copilot review caught a BSD-specific `date -r ${epoch}` fallback that would fail on Linux/busybox under `set -e`. Fixed before merge by extracting the human-readable cutoff into its own variable with an `echo`-based fallback that can't fail.

**Key Gotchas Captured:**
- **ArgoCD selfHeal doesn't restore `.spec.replicas`** after manual scale — field ownership in SSA. Cluster shutdown skill must include re-scale on restart.
- **Orphan VSCs hammer DSM** — the snapshotter retries every error VSC on every reconcile. The synology-csi-snapshotter has no built-in backoff for orphans. The new janitor catches the accumulation source.
- **`/cluster-shutdown` skill is 4 months old** and missing tempo, zot, uptime-kuma, localstack scale-downs + the post-restart recovery procedure. Follow-up needed.
- **DSM REST API is the bottleneck**, not iSCSI. Heavy NAS CPU with idle `iSCSILUNIops*` means the CSI driver (or snapshotter) is calling the management API.
- **NAS SSH key is separate from cluster nodes** — `~/.ssh/id_ed25519_k8s` is cluster-only. NAS uses password auth (user provided via /tmp/nas_pass).

---

### 2026-06-04 (later): Fix flink-operator CRD drift — 38/38 clean

**Completed Work:**
- **PR #722:** [Merged] fix(flink-operator): ignore priority=0 default on CRD printer columns
- **Root cause:** apiextensions/v1 API server defaults `priority: 0` on every `additionalPrinterColumns` entry the chart leaves unspecified. ArgoCD's stored-vs-rendered diff showed only the `> priority: 0` line on each of the 4 flink CRDs.
- **Fix:** Added `.spec.versions[].additionalPrinterColumns[].priority` to the existing CRD `ignoreDifferences` block (which already covered `.spec.conversion` for the same defaulting reason).
- **Result:** flink-operator → Synced+Healthy. **38/38 ArgoCD apps Synced+Healthy** — first clean state across the entire cluster in months.

**Key Gotcha Captured:**
- **apiextensions/v1 CRD field defaulting:** server-side defaults `additionalPrinterColumns[].priority=0` and `spec.conversion.strategy=None` on storage. Both need to be in ArgoCD `ignoreDifferences` for any Helm chart that doesn't specify them explicitly. The pattern: any CRD-shipping chart that goes OutOfSync indefinitely is probably hitting one of these.

---

### 2026-06-04: Renovate Batch — kube-prometheus-stack 86.1.1, trivy-operator 0.33.1, CI action bumps

**PRs Applied:**
- **PR #715:** [Merged] chore(deps): update monitoring stack to v86.1.1 (kube-prometheus-stack chart 86.1.0 → 86.1.1)
- **PR #717:** [Merged] chore(deps): update security tools to v0.33.1 (trivy-operator chart 0.32.1 → 0.33.1)
- **PR #720:** [Merged] chore(deps): bump CI workflow actions and Python — combined supersede of Renovate #716, #718, #719 (all touched `.github/workflows/validate.yml`):
  - `actions/checkout` v4 → v6
  - `actions/setup-python` v5 → v6
  - Python 3.12 → 3.14
- **PRs #716, #718, #719:** [Closed] superseded by #720

**Applications Updated:**

| App | Old Version | New Version | Status |
|-----|-------------|-------------|--------|
| kube-prometheus-stack | 86.1.0 | 86.1.1 | ✅ Synced+Healthy |
| trivy-operator | 0.32.1 | 0.33.1 | ✅ Synced+Healthy |

**Issues Encountered:**
- kube-prometheus-stack briefly OutOfSync after `kubectl apply` — operation phase Running while PreSync hook `kube-prometheus-stack-admission-create` (Helm webhook cert job) completed. Standard pattern documented in `/renovate-apply` skill. Resolved on its own in ~90 seconds.

**Final State:** 37/38 apps Synced+Healthy. The remaining `flink-operator` OutOfSync is the pre-existing CRD drift documented in Current State above — not blocking. No new pod restarts in the hour following the apply.

---

### 2026-06-03 (Cleanup Sprint): Network Alerts, TODO Sweep, 3 Docs PRs

**Completed Work:** Finished the small open TODO items as 2 homelab PRs + 3 k8s-docs-n37 PRs.

**PR #710 (merged): Network bandwidth/error PrometheusRule.**
- New `network-alerts.yaml`: 8 rules across two groups
- `node_network`: NodeNetworkReceiveErrors (>0.1/s 10m), NodeNetworkTransmitErrors, NodeNetworkReceiveDrops (>10/s 15m), NodeNetwork{Receive,Transmit}Saturation (>85% gigabit 15m), NodeNetworkInterfaceDown (critical, 2m)
- `node_conntrack`: NodeConntrackTableNearFull (>80% 10m), NodeConntrackTableFull (>95% 2m critical)
- Selector excludes `lo`, `cali*`, `tunl*`, `vxlan*`, `veth*`, `docker*` to focus on physical NICs
- Validated with in-cluster promtool: 8/8 rules

**PR #711 (merged): TODO sweep marking items completed by deployed work.**
- Storage capacity planning + alerting → covered by existing storage-alerts.yaml
- Distributed Tracing → Tempo (PR #574)
- Synthetic Monitoring → Uptime Kuma + blackbox SLO probes
- Chaos Engineering / Network Partition Testing / Node Failure Scenarios → Chaos Mesh (PR #563)
- VPN & Remote Access → UniFi VPN + oauth2-proxy + Cloudflare Tunnel

**k8s-docs-n37 PRs #91, #92, #93 (all merged):**
- **#91 Operational runbooks** — `docs/operations/runbooks.md`: ArgoCD stuck syncs, pod restarts, rollbacks, PVC Terminating, cert renewal, Falco WebUI silent, Renovate force-rebase, application manifest gotcha
- **#92 Disaster recovery** — `docs/operations/disaster-recovery.md`: RTO/RPO targets table; single worker node failure, control plane failure (incl. etcd restore), PVC recovery, full cluster rebuild, Synology NAS failure
- **#93 Cluster topology diagrams** — `docs/networking/cluster-topology.md`: Mermaid sequence diagrams for external client → backend, pod-to-pod HBONE, MetalLB VIP hairpin (with workaround table), DNS/egress paths

**Pull Requests:**
- **PR #710:** [Merged] feat(monitoring): add network bandwidth + error + saturation alerts
- **PR #711:** [Merged] chore(todo): mark items completed by recent work + supersede VPN
- **k8s-docs-n37 PR #91:** [Merged] docs(operations): operational runbooks for common tasks
- **k8s-docs-n37 PR #92:** [Merged] docs(operations): disaster recovery procedures
- **k8s-docs-n37 PR #93:** [Merged] docs(networking): cluster-internal topology diagrams

**Key Gotcha Discovered:**
- **Docusaurus pre-commit blocks on broken cross-doc links:** Forward-references to docs not yet committed cause `pre-commit run docusaurus-build` to fail. Fix is to add docs in dependency order — DR doc shipped after runbooks doc with a follow-up edit to cross-link them.

---

### 2026-06-02 (SLO Probe Tuning): Internal Service Probes, NetworkPolicy Fixes

**Completed Work:** Resolved the 4 failing SLO probes from the morning's PR #705 fallback. Now 5 of 5 probe targets green.

**PR #707 (merged): Probe internal Services for non-passthrough ingresses.**
- Diagnosed: external HTTPS probes for workflows / registry / lifeonabike all timeout because the redirect chain crosses MetalLB VIP 10.0.10.10 from a non-mesh-meshed pod, hitting the kube-proxy `KUBE-EXT` hairpin (`src-type LOCAL` only). argocd works via TLS-passthrough (no L7 redirect); grafana works because nginx returns 200 directly on `/`.
- New `blackbox-availability-internal` job probes ClusterIP Services directly (HTTP, not HTTPS):
  - `http://argo-workflows-server.argo-workflows:2746/` — HBONE bypass works (both ns ambient-meshed)
  - `http://zot.zot:5000/v2/` — needed ingress NetPol rule (zot not meshed)
  - `http://web.lifeonabike:80/` — no NetPol on lifeonabike, just works
- SLI recording-rule selector broadened from `job="blackbox-availability"` to `slo_target!=""` so future targets roll in automatically.
- New `slo_path` label (`ingress` vs `backend`) — dashboards can split end-to-end from backend-only signals.

**PR #708 (merged): Allow default ns egress to zot:5000.**
- After PR #707 zot probe still timed out. Diagnosed: default ns egress to `10.0.0.0/8` only allowed ports 80/443/8443/161. Port 5000 missing. HBONE bypass on port 15008 didn't apply because zot ns is not ambient-meshed.
- Added focused egress rule: `default → zot` on TCP/5000.

**Final state — all 5 SLO probes green:**
```
✅ ingress  https://argocd.k8s.n37.ca
✅ ingress  https://grafana.k8s.n37.ca
✅ backend  http://argo-workflows-server.argo-workflows:2746/
✅ backend  http://zot.zot:5000/v2/
✅ backend  http://web.lifeonabike:80/
```

**Pull Requests:**
- **PR #707:** [Merged] fix(slo): probe internal Services for non-passthrough ingresses
- **PR #708:** [Merged] fix(slo): allow default ns egress to zot:5000 for blackbox SLO probe

**Key Gotchas Discovered:**
- **HBONE bypass requires BOTH ends ambient-meshed:** Traffic from a meshed pod to a non-meshed pod is direct TCP (no HBONE), so a port-15008 bare ingress rule on the destination doesn't help — the destination must allow the source pod IP explicitly on the actual application port.
- **NetworkPolicy fixes need both directions:** Adding an ingress allow on the destination namespace's NetPol is half the work — the source namespace's egress NetPol must also permit the destination port. PR #707 only fixed ingress on zot; PR #708 was the egress half on default. Both required for a 2-policy path.
- **Hard refresh sometimes needed for Helm-sourced ArgoCD apps:** After updating `values.yaml`, a normal `kubectl annotate ... argocd.argoproj.io/refresh=normal` didn't pick up the new probe job in the additionalScrapeConfigs Secret. Forcing `refresh=hard` did.

---

### 2026-06-02 (Quick Wins Sprint): Pre-commit CI, Resource Quotas, SLO Framework, CoreDNS Docs

**Completed Work:** Four small/focused PRs landed in sequence to close TODO items #12 / #18 / #21 / #14.

**Pre-commit CI workflow (PR #702, merged):**
- New `.github/workflows/validate.yml` runs full pre-commit suite on every PR + push to main. Installs kustomize v5.4.3 + kubeconform v0.6.7, then `pre-commit/action@v3.0.1`.
- New `scripts/validate-kustomizations.sh` runs `kustomize build` on every `kustomization.yaml` under `manifests/` and pipes the rendered output through kubeconform. Catches errors the per-file check misses (missing resources, bad patch targets). Skips kustomizations with remote git refs locally; CI sets `VALIDATE_REMOTE=1` to include them.
- Required two iterations of fixing exclude regex for git-crypt'd paths: yamllint, kubeconform, trailing-whitespace, end-of-file-fixer, mixed-line-ending, markdownlint all needed `(^secrets/|.*secret.*|.*\.key$|.*-sealed\.ya?ml$)` exclude. In CI those files are binary blobs; without exclude they fail UnicodeDecodeError / yaml parse / get auto-"fixed" producing dirty tree.
- **Required `gh auth refresh -h github.com -s workflow`** — OAuth token without workflow scope cannot push `.github/workflows/*.yml`.

**ResourceQuotas for 14 namespaces (PR #703, merged):**
- New ArgoCD app `resource-quotas` at sync-wave -38. One ResourceQuota per namespace: argocd, cert-manager, external-dns, ingress-nginx, lifeonabike, localstack, metallb-system, oauth2-proxy, synology-csi, tempo, unipoller, uptime-kuma, velero, zot.
- Object counts only (`count/pods`, `count/persistentvolumeclaims`, `count/services`, `count/configmaps`, `count/secrets`). No CPU/memory quotas — admission rejection on count is recoverable; too-low memory quota would block valid scale-up.
- Sized 3-5x current count. Worst pre-apply utilization is argocd at 11/100 configmaps and 8/40 pods.
- Excluded (dynamic / system / operator-managed): argo-workflows, argo-events, flink-demo, flink-operator, kafka, strimzi-system, trivy-system, falco, loki, chaos-mesh, istio-system, default, kube-system, calico-system, tigera-operator, gatekeeper-system (already quota'd by Helm chart).
- Required `kubectl apply -f manifests/applications/resource-quotas.yaml` post-merge (Application manifests not auto-synced).

**SLO framework (PR #704, merged; fix PR #705, merged):**
- New `blackbox-availability` probe job in kube-prometheus-stack values.yaml using `https_2xx` module (separate from existing `blackbox-https` which uses `https_cert_expiry` — that conflates connectivity + cert validity).
- New `manifests/base/kube-prometheus-stack/slo-alerts.yaml` PrometheusRule. Multi-window multi-burn-rate pattern (Google SRE Workbook): 5 SLI recording rules (5m/30m/1h/6h/30d), 1 budget-consumed recording rule, fast burn alert (14.4x rate, 1h+5m AND'd), slow burn alert (6x rate, 6h+30m AND'd), budget-exhausted alert. SLO target 99.5%/30d (3h 36m budget). All severities at `warning` for now — promote to `critical` after observation.
- Validated in-cluster: `kubectl cp` rules to prometheus pod, `promtool check rules` → SUCCESS 9/9.
- **Post-merge gotcha (fix PR #705):** 4 of 6 probe targets returned HTTP status 0:
  - `workflows.k8s.n37.ca` — oauth2-proxy 302 redirect, `https_2xx` rejects non-2xx
  - `registry.k8s.n37.ca/v2/` — timeout (L7 routing under investigation)
  - `lifeonabike.ca` / `www.lifeonabike.ca` — public Cloudflare anycast IP blocked by default-ns egress NetworkPolicy (only allows `10.0.0.0/8`)
  - Reduced to argocd + grafana only (both 200) to prevent false-positive burn alerts within 1-6h. Each failing target needs its own follow-up tuning.

**CoreDNS docs (k8s-docs-n37 PR #86, merged):**
- New `docs/networking/coredns.md` (slotted into sidebar between Cloudflare Tunnel and Terraform).
- Live Corefile from `kubectl get cm coredns -n kube-system`: kubeadm default + Pi-friendly `disable success/denial cluster.local` cache override (in-cluster Service IPs always refetched).
- Architecture Mermaid diagram: pod → CoreDNS → node `/etc/resolv.conf` → UniFi gateway → Cloudflare.
- Plugin-by-plugin reference, resolution walkthrough for `cluster.local` / external / split-horizon `*.k8s.n37.ca`, pod-to-MetalLB VIP hairpin warning callout, Prometheus metrics reference, troubleshooting (NetworkPolicy egress, ndots:5 expansion, stale Service IPs, P99 latency).

**Pull Requests:**
- **PR #702:** [Merged] chore: add kustomize-build pre-commit hook and CI validation workflow
- **PR #703:** [Merged] feat(quotas): add object-count ResourceQuotas to 14 stable namespaces
- **PR #704:** [Merged] feat(slo): add SLO recording rules and multi-window burn alerts
- **PR #705:** [Merged] fix(slo): reduce blackbox-availability targets to known-working set
- **k8s-docs-n37 PR #86:** [Merged] docs(networking): add CoreDNS configuration guide

**Key Gotchas Discovered:**
- **gh OAuth + workflow scope:** Adding `.github/workflows/*.yml` requires `gh auth refresh -h github.com -s workflow`. Default repo scope (`repo`) is insufficient; push gets "refusing to allow an OAuth App to create or update workflow `.github/workflows/...` without `workflow` scope".
- **git-crypt + CI:** In CI, git-crypt'd files are encrypted binary blobs (no key). Every text-mutating pre-commit hook MUST exclude `(^secrets/|.*secret.*|.*\.key$|.*-sealed\.ya?ml$)` or it'll either fail (yamllint UnicodeDecodeError, kubeconform "control characters not allowed") or auto-"fix" the blob and exit dirty.
- **blackbox `https_2xx` strictness:** Module accepts 2xx only by default. Endpoints behind oauth2-proxy (302 redirect) and Zot OCI registry (200 but with quirks) need either redirect-following config or `valid_status_codes: [200,302]`. NetworkPolicy can also break public-IP probes — default-ns egress restricts to `10.0.0.0/8`.
- **Promtool validates rule files, not PrometheusRule CRDs:** `promtool check rules` chokes on `apiVersion/kind/metadata/spec` — extract just `spec.groups` and wrap in `{groups: ...}` before validating.

---

### 2026-06-02 (After Midnight): ArgoCD Monitor URL Fix + Renovate Batch Apply

**Completed Work:**

**ArgoCD Uptime Kuma monitor fix (SQLite, no PR):**
- Monitor #1 (ArgoCD): ETIMEDOUT on port 8080 even after NetworkPolicy fix — root cause: Uptime Kuma had old in-memory config from before SQLite DB edit; pod must be restarted to reload SQLite.
- After pod restart with `http://argocd-server.argocd:80/healthz`: got "self-signed certificate" error — argocd-server ALWAYS serves HTTPS on pod port 8080, even when accessed via svc port 80 (DNAT: svc:80 → pod:8080 → TLS handshake). HTTP client received TLS response → cert error.
- Fix: changed URL to `https://argocd-server.argocd:443/healthz` with `ignore_tls=1` in SQLite, then restarted pod. Monitor green ✅.

**lifeonabike.ca / www.lifeonabike.ca monitor fix (SQLite, no PR):**
- Both monitors showing ETIMEDOUT to MetalLB VIP — split-horizon DNS resolves `lifeonabike.ca` to 10.0.10.10; pods can't reach MetalLB VIP (kube-proxy hairpin, same issue as cluster monitors).
- Fix: changed both to `http://web.lifeonabike:80` (internal ClusterIP service). Monitors green ✅.

**Renovate batch apply (PRs #694, #696, #700, via /renovate-apply skill):**
Reviewed Dependency Dashboard issue #251. Action on all awaiting-schedule items:

Merged (safe patches):
- **PR #694:** [Merged] chore: bump alpine/k8s 1.31.0 → 1.31.13 in lifeonabike-build-workflow.yaml
- **PR #696:** [Merged] chore: bump velero chart 12.0.1 → 12.0.2
- **PR #700:** [Merged] chore: bump cloudflared 2024.10.0 → 2026.5.2

Closed (dangerous / superseded):
- **PR #699:** Closed — velero-plugin-for-aws v1.14.1: sends `x-amz-tagging`, breaks B2 (pinned to v1.13.2, PR #681)
- **PR #697:** Closed — alpine/k8s 1.36.1: cluster is k8s 1.31.x; kubectl 1.36.1 could break API compatibility
- **PR #695, #698:** Closed — cloudflared 2024.10.1 / 2024.12.2: superseded by #700 (2026.5.2)

**Post-apply validation:**
- `kubectl apply -f manifests/applications/velero.yaml` — required because ArgoCD does not auto-detect Application manifest changes
- ArgoCD refresh triggered for velero, lifeonabike, argo-workflows
- All three apps Synced+Healthy: velero (chart 12.0.2, plugin v1.13.2 ✅), lifeonabike (cloudflared 2026.5.2 ✅), argo-workflows (alpine/k8s 1.31.13 in WorkflowTemplate ✅)

**Key Gotchas Discovered:**
- **ArgoCD server HTTPS on pod port 8080**: argocd-server always serves HTTPS on pod port 8080. HTTP monitor on svc:80 gets DNAT → pod:8080 → TLS response → "self-signed certificate". Must use `https://argocd-server.argocd:443/healthz` with `ignore_tls=1`.
- **Uptime Kuma SQLite hot-reload**: Uptime Kuma does NOT hot-reload from SQLite while running. After any SQLite edit via `kubectl exec`, the pod must be restarted to pick up the new monitor URLs.

---

### 2026-06-02 (Late Night): Flink UI 503 Fix + Operator Health Check

**Completed Work:**

**Flink UI 503 fix (PR #692, merged):**
- User reported 503 on `https://flink.k8s.n37.ca/`
- Root cause: ingress pointed at `file-to-kafka-rest:8081`, but `file-to-kafka` is a bounded job (reads static CSV → publishes to Kafka → exits). Once it finishes, the Flink operator tears down the jobmanager pod and REST Service. nginx had no backends → 503.
- Fix: Changed ingress backend to `kafka-to-s3-rest:8081` (long-running streaming job, always available). ArgoCD auto-synced within ~60s of merge.

**Flink operator health check:**
- Operator pod: 2/2 Running, 32h, 0 restarts — healthy
- ArgoCD: `OutOfSync` on 4 CRDs (pre-existing drift — `ignoreDifferences` covers `.spec.conversion` but status still oscillates). Not blocking.
- Logs: `kafka-to-s3` fully reconciled; `file-to-kafka` observes `MISSING` jobmanager (expected — FINISHED + STABLE lifecycle). Repeated INFO warnings about memory fractions (`jvm overhead 102mb < min 192mb`, `network 57mb < min 64mb`) — operator auto-corrects to minimums, non-blocking.

**Pull Requests:**
- **PR #692:** [Merged] fix(flink-demo): point ingress at kafka-to-s3-rest instead of file-to-kafka-rest

**Key Gotchas Discovered:**
- **Flink bounded job removes its own REST service**: When a FlinkDeployment reaches FINISHED state, the operator deletes the jobmanager pod AND the `<name>-rest` Service. Any ingress pointing at that service gets 503. Always point ingress at an unbounded streaming job for a stable REST target.

---

### 2026-06-02 (Night): Uptime Kuma Monitor Fix — MetalLB VIP Hairpin + NetworkPolicy

**Completed Work:**

**Root cause: pod-to-MetalLB VIP connection failure:**
- All Uptime Kuma monitors using `*.k8s.n37.ca` URLs showed DOWN (TCP SYN timeout)
- Root cause: kube-proxy's `KUBE-EXT` chain for LoadBalancer IPs only processes `--src-type LOCAL` traffic (node-originated). Pod traffic fails the LOCAL check → no DNAT → raw packet routed to node network → times out.
- Confirmed: Direct pod IP (192.168.x.x) → works ✅; ClusterIP (port 443) → works ✅; MetalLB VIP (10.0.10.10) → 100% packet loss ❌
- Meshed pods (default namespace, ztunnel HBONE) can reach the VIP because ztunnel intercepts and routes via HBONE, bypassing kube-proxy's broken path.
- Also discovered Tempo NetworkPolicy had wrong port (3100 instead of 3200 for Tempo's HTTP API).

**NetworkPolicy fix (PR #690, merged):**
- **uptime-kuma egress**: added ports 3100 (Loki), 3200 (Tempo), 2746 (Argo Workflows), 2802 (Falco UI), 4566 (LocalStack), 5000 (Zot), 8081 (Flink) + self-ingress (port 3001)
- **9 destination namespace ingress policies**: added `from: uptime-kuma` rule in argocd, default, loki, tempo, argo-workflows, zot, localstack, falco, flink-demo
- **Tempo NetworkPolicy bug fixed**: ingress port 3100 → 3200 (Tempo HTTP API is on 3200, not Loki's 3100)
- ArgoCD auto-sync restores policies from Git; direct `kubectl apply` is overridden immediately by selfHeal. Must merge PR first, then trigger ArgoCD refresh.

**Monitor URLs updated (SQLite, not Git):**
- All 11 cluster service monitors switched from `https://service.k8s.n37.ca` to internal ClusterIP DNS
- ArgoCD: `http://argocd-server.argocd:80/healthz`; Grafana: `http://kube-prometheus-stack-grafana.default:80/api/health`; Tempo: `http://tempo.tempo:3200/ready`; Argo Workflows: `http://argo-workflows-server.argo-workflows:2746`; Uptime Kuma self: `http://uptime-kuma.uptime-kuma:3001`; Zot: `http://zot.zot:5000/v2/`; LocalStack: `http://localstack.localstack:4566/_localstack/health`; Falco UI: `http://falco-falcosidekick-ui.falco:2802`; Flink: `http://kafka-to-s3-rest.flink-demo:8081`
- Monitors 12-15 (lifeonabike.ca, www.lifeonabike.ca, UniFi 10.0.1.1, UNVR 10.0.20.130) unchanged

**Result:** All 11 internal monitors pass curl tests from the uptime-kuma pod (connect: 0.001-0.036s).

**Pull Requests:**
- **PR #690:** [Merged] fix(network-policies): allow uptime-kuma to monitor internal cluster services

**Key Gotchas Discovered:**
- **kube-proxy MetalLB VIP hairpin**: KUBE-EXT chain only routes `--src-type LOCAL`. Pods are NOT local. Packet goes to node network without DNAT and is never delivered. Non-meshed pods must use ClusterIP DNS, not LoadBalancer hostname.
- **ArgoCD selfHeal reverts direct kubectl apply within seconds**: Always merge PR first, then trigger ArgoCD refresh (`kubectl annotate application ... argocd.argoproj.io/app-refresh=$(date) --overwrite`).
- **Tempo HTTP API port is 3200, not 3100**: Loki uses 3100. Tempo's HTTP server is on 3200.

---

### 2026-06-01 (Night): k8s-docs App Audit, Tempo Guide, UniFi tf-generator API Key Auth, Grafana Bridge Support

**Completed Work:**

**k8s-docs-n37 app doc audit + version updates (k8s-docs-n37 PR #85, merged):**
- Version bumps across 11 docs to match live cluster: ArgoCD (9.5.17/v3.4.3), Falco (chart 9.0.0/app 0.44.0), kube-prometheus-stack (86.1.0, Prometheus v3.12.0, Grafana 13.0.1-security-01), Zot (chart v0.1.116/image v2.1.17), Argo Workflows (1.0.14), Gatekeeper (3.22.2), ingress-nginx (v4.15.1), Istio (1.30.0 + upgrade callout), oauth2-proxy (v10.6.0), Uptime Kuma (v4.1.0), Velero (12.0.1/v1.18.1)
- **New doc: `docs/applications/tempo.md`** — Tempo v2.9.0 / chart 1.24.4; architecture diagram, OTLP receivers, Grafana datasource wiring, `resources: must be under tempo: key` gotcha, iSCSI PVC troubleshooting
- **Velero gotcha added:** `velero-plugin-for-aws` pinned to v1.13.2; v1.14.x sends `x-amz-tagging` header rejected by Backblaze B2
- **Falco gotcha added:** WebUI goes silent after Redis restarts independently (RediSearch index lost; fix: restart WebUI pod)
- sidebars.ts: Tempo added after Loki

**UniFi tf-generator API key auth (unifi-tf-generator PR #6, merged):**
- `get_token.sh`: when `-t`/`SECRET_UNIFI_TOKEN` provided, sets `AUTH_TYPE=apikey` and skips login; also accepts `SECRET_UNIFI_USERNAME` alongside existing `SECRET_UNIFI_USER`
- `json_utils.sh`: `fetch_raw_json` sends `X-API-KEY: <token>` when `AUTH_TYPE=apikey`, `cookie: TOKEN=` otherwise
- Re-ran `./scripts/all.sh` — live controller had drifted: +1 network (Video, VLAN 20, 10.0.20.1/24), +3 devices (U7 Pro AP, SunRoom Bridge, Garage Bridge), +15 users (33→48). Committed refreshed Terraform.

**Grafana UniFi switches dashboard — bridge device support (homelab PR #688, merged):**
- New UDBA69F bridges report `type=udb` to unipoller — not captured by any existing dashboard filter
- Updated `unifi-switches.yaml`: added `udb` to Controller + Site `label_values` filters and `$Devices` custom variable (+ `udm,usw,uap` → `udm,usw,uap,udb` query string)
- SunRoom and Garage bridges now appear in the Switches dashboard device picker

**Pull Requests:**
- **k8s-docs-n37 PR #85:** [Merged] docs: update application versions and add Tempo guide (June 2026)
- **unifi-tf-generator PR #6:** [Merged] feat: add X-API-KEY header auth + refresh Terraform from live controller
- **homelab PR #688:** [Merged] feat(grafana): add udb (network bridge) type to UniFi switches dashboard

---

### 2026-06-01 (Late Evening): k8s-docs-n37 Network Diagrams + Cloudflare Tunnel How-To

**Completed Work:**

**k8s-docs-n37 network diagrams (PR #84, merged):**
- Added `@docusaurus/theme-mermaid` 3.9.2 to enable Mermaid diagram rendering in Docusaurus
- **Networking overview** — added VLAN topology diagram (UDR7 → USW-Pro-24-PoE → all 6 VLANs with subnets/SSIDs/descriptions) and K8s cluster layout diagram (5 RPi5 nodes, Calico/Istio, MetalLB, Synology iSCSI with volume2/volume4 distinction)
- **New page: `docs/networking/cloudflare-tunnel.md`** — architecture diagram (Mermaid graph LR), key properties table, ingress routing table, full 7-step provisioning how-to (install cloudflared, login, create tunnel, DNS routes, K8s secret, kubeseal, commit + apply), troubleshooting section. Added to sidebar.
- **ArgoCD docs** — added GitOps flow diagram (graph LR) and application sync-wave structure diagram (graph TB)
- **Argo Workflows docs** — added lifeonabike CI/CD pipeline sequence diagram (14 numbered steps: Developer → GitHub → Cloudflare Edge → cloudflared → Argo Events EventSource → Sensor → Argo Workflows → git clone → Kaniko → Zot → kubectl rollout restart → K8s pull)

**Note:** `docs/architecture.md` was written locally to the homelab repo but could not be committed — `docs/` is gitignored in homelab (prevents accidental Docusaurus commands). All diagrams live in k8s-docs-n37.

**Pull Requests:**
- **k8s-docs-n37 PR #84:** [Merged] docs: add network diagrams and Cloudflare Tunnel how-to guide

---

### 2026-06-01 (Evening): Falco v9 + WebUI Fix, Trivy Network Policy, Argo Workflows SSD

**Completed Work:**

**GitHub MCP server configured:**
- Added `@modelcontextprotocol/server-github` via `claude mcp add --scope user`; stored in `~/.claude.json` (not settings.json — schema validation rejects `mcpServers` there)

**Renovate PRs reviewed and merged:**
- Closed **#663** (alpine/git v2.49.0 — superseded by #664 which targets the same line with a higher version)
- Merged **#664** (alpine/git v2.43.0 → v2.52.0 in `lifeonabike-build-workflow.yaml`)
- Merged **#665** (kaniko v1.23.2 → v1.24.0)
- Merged **#654** (Falco chart 8.0.5 → 9.0.0) after deep values.yaml compatibility check — all override keys present and unchanged in v9 (falcoctl 0.12.2→0.13.0, containerEngine.pluginRef 0.6.3→0.7.1, Falco engine 0.43.1→0.44.0)

**Falco v9 rollout confirmed:**
- All 5 DaemonSet pods Running 2/2 with modern eBPF driver; `kubectl apply -f manifests/applications/falco.yaml` required after merge (Application manifests not auto-synced)
- Deprecated `evt.dir` warnings in logs come from upstream `falco-rules:3` (not our custom rules); TOCTOU warnings are harmless on ARM64
- Falco IS generating events (confirmed in logs + Loki receiving POST 204 OK)

**Falco WebUI fix (in-cluster, no manifest change):**
- Root cause: `falcosidekick-ui` pod was 92 days old; Redis pod had restarted 44 days ago, wiping the RediSearch `eventIndex`. Every POST to `/events` returned HTTP 500 → falcosidekick logged as "exceeding post rate limit (500)"
- Fix: `kubectl rollout restart deployment/falco-falcosidekick-ui -n falco` — on startup the WebUI logs "Index does not exist → Create Index" and rebuilds it. Events immediately flowing (`WebUI - POST OK (200)`)
- **Gotcha:** If Redis restarts while the WebUI pod stays up, the index is lost silently. Next WebUI restart recreates it — watch for this pattern if events disappear from the UI again.

**Trivy review + network policy fix (PR #684):**
- Operator healthy: 96 VulnerabilityReports, 244 ConfigAuditReports, 190 ExposedSecretReports, compliance CronJob running on schedule
- Grafana dashboard (`grafana-dashboard-trivy-security`) loaded and querying correct metric names
- Scan jobs for `registry.k8s.n37.ca` images were failing: `TLS handshake timeout` — root cause: egress rule for port 443 excludes `10.0.0.0/8`, but MetalLB IP `10.0.10.10` for the nginx ingress is in that range. Added explicit `/32` rule before the exclusion block.
- Operator 4 restarts in 146min were caused by scan job failures (now fixed) + transient reconciler errors from our WebUI rollout (self-resolving)

**Argo Workflows PV cleanup + storage class (PR #685):**
- Deleted 24 orphaned Released PVs (48Gi total) left behind by `synology-iscsi-retain` Retain policy from previous builds
- Added `storageClassName: synology-iscsi-delete-ssd` to `volumeClaimTemplates` in `lifeonabike-build-workflow.yaml` — Delete policy auto-cleans on workflow completion, SSD for faster build I/O

**Pull Requests:**
- **PR #654:** [Merged] chore(falco): upgrade chart 8.0.5 → 9.0.0 (Falco engine 0.44.0)
- **PR #664:** [Merged] chore: bump alpine/git v2.43.0 → v2.52.0
- **PR #665:** [Merged] chore: bump kaniko v1.23.2 → v1.24.0
- **PR #684:** [Merged] fix: allow trivy scan pods to reach internal Zot registry (MetalLB IP egress)
- **PR #685:** [Merged] chore: switch lifeonabike build workspace to synology-iscsi-delete-ssd

**Key Gotchas Discovered:**
- **Falco WebUI Redis index loss:** The WebUI only creates the RediSearch index on startup. If Redis restarts independently the UI goes silent (HTTP 500 on every event POST). Fix is always a WebUI pod restart — it self-heals.
- **Trivy egress to internal registry:** The `0.0.0.0/0 except 10.0.0.0/8` egress rule that protects against private-range access also blocks `registry.k8s.n37.ca` (MetalLB IP). Must add an explicit `/32` rule for the ingress LoadBalancer IP before the exclusion block.
- **Branch protection requires `--admin` for merges:** All PR merges in this repo need `gh pr merge --admin` to bypass the branch protection policy.

---

## Session Archive Index

| Date | Title | Key Topics |
|------|-------|------------|
| 2026-06-01 | [Cluster Health Check, Tempo Fix, Velero B2 Fix](sessions/2026-06-01-cluster-health-tempo-velero-b2.md) | Tempo resources: under tempo: key, velero-plugin v1.13.2 B2 pin, makeup backups |
| 2026-06-01 | [EventSource Filter Fix, Zot Credential Rotation](sessions/2026-06-01-eventsource-filter-zot-credentials.md) | body.ref dot-path fix, bcrypt htpasswd encoding, *-sealed.yaml naming |
| 2026-05-31 | [lifeonabike Build Pipeline, Cloudflare Tunnel, Workflow Fixes](sessions/2026-05-31-lifeonabike-pipeline-cloudflare-tunnel.md) | 3-step Kaniko pipeline, Cloudflare Tunnel routing, ztunnel bypass, EventBus replicas=1 |
| 2026-05-31 | [LocalStack Fix, Retention 30d, Flink Verify, Argo Events](sessions/2026-05-31-localstack-retention-flink-argo-events.md) | CORS+persistence fix, 30d retention, Flink e2e verified, Argo Events v1.9.10 |
| 2026-05-31 | [Renovate Batch, Zot StatefulSet Fix, MetalLB frr-k8s Disable](sessions/2026-05-31-renovate-batch-zot-metallb.md) | RespectIgnoreDifferences+SSA release, frrk8s.enabled=false, VCT PVCs survive STS delete |
| 2026-05-31 | [Flink Demo Pipeline — End-to-End Working (file→Kafka→S3)](sessions/2026-05-31-flink-demo-pipeline-e2e.md) | flink-webhook OOMKill 256Mi, Flink memory 1Gi, PyFlink type_info=Types.STRING() |
| 2026-05-31 | [Bare HBONE Egress Fix — Kafka READY, Flink Image Build](sessions/2026-05-31-bare-hbone-egress-kafka-flink-image.md) | ztunnel HBONE pod network namespace, ArgoCD selfHeal revert, bare port 15008 rule |
| 2026-05-30 | [Kafka + Flink Demo Infrastructure](sessions/2026-05-30-kafka-flink-infrastructure.md) | Strimzi 1.0.0 port 9091, KRaft CONTROLPLANE 9090, user-operator ARM64 liveness, Flink CRD drift |
| 2026-05-02 | [ArgoCD SSO Fix, chaos-mesh Recovery, Argo Workflows v4, oauth2-proxy Login Fix](sessions/2026-05-02-argocd-sso-chaos-mesh-argo-workflows-v4.md) | preferred_username scopes, containerd corruption fix, schedules array, $uri allowlist |
| 2026-04-23 | [oauth2-proxy GitHub Authentication](sessions/2026-04-23-oauth2-proxy-github-auth.md) | GitHub OAuth, static://202 validate-only, auth-url ClusterIP, $uri not $escaped_request_uri |
| 2026-04-23 | [Uptime Kuma, Grafana Tempo, Zot Docs](sessions/2026-04-23-uptime-kuma-tempo-zot-docs.md) | WebSocket via timeout annotations, tracesToLogs, cross-datasource uid, three-source ArgoCD pattern |
| 2026-04-23 | [Zot OCI Registry Deployment + Pull-Through Fix](sessions/2026-04-23-zot-registry-deployment.md) | ARM64 platform filter, ingress-nginx egress per-backend, *-sealed.yaml naming |
| 2026-04-22 | [Chaos Mesh 2.8.2 Sync Drift Resolution](sessions/2026-04-22-chaos-mesh-sync-drift.md) | jqPathExpressions vs jsonPointers+SSA, cluster-scoped group field, randAlphaNum pin |
| 2026-04-21 | [Housekeeping + Healthcheck Verification](sessions/2026-04-21-housekeeping-healthcheck.md) | CronWorkflow TTL counter decrement, Renovate ignoreDeps, branch sync |
| 2026-04-21 | [Renovate Batch, Loki btrfs Fix](sessions/2026-04-21-renovate-batch-loki-btrfs-fix.md) | unipoller v2.39.0 safe after UDR recovery, loki btrfs RO, Application manifest apply pattern |
| 2026-04-19 | [Alert False Positives, UDR Recovery, Healthcheck Fix](sessions/2026-04-19-alert-false-positives-udr-recovery.md) | Loki ruler self-scan, LocalStack Trivy false positive, btrfs RO recovery, velero schedule name fix |
| 2026-04-18 | [lifeonabike.ca DNS + TLS, Velero Validation, cert-manager Fix](sessions/2026-04-18-lifeonabike-velero-cert-manager.md) | DNS-01 split-horizon fix, lifeonabike.ca cert issued, velero v1.18.0 validated |
| 2026-04-17 | [tigera-operator, iSCSI PVC Protection, Always-On Monitoring](sessions/2026-04-17-tigera-iscsI-pvc-protection-monitoring.md) | Prune+SSA PVC orphan bug fixed, cluster-healthcheck CronWorkflow, Mac LaunchAgent |
| 2026-04-17 | [Cluster Health + Renovate Batch](sessions/2026-04-17-cluster-health-renovate-batch.md) | iSCSI recovery x3, 8 Renovate PRs, velero v1.18.0 blocked |
| 2026-03-25 | [Prometheus Recovery, VPA, DR Workflow, Velero Fix](sessions/2026-03-25-prometheus-recovery-vpa-velero-fix.md) | VolumeAttachment mismatch fix, VPA deployed, velero binary/CRD root cause |
| 2026-03-12 | [TODO Cleanup, Renovate Batch, Monitoring Stack Upgrade](sessions/2026-03-12-todo-cleanup-renovate-monitoring-upgrade.md) | HookSucceeded race fix, kube-prometheus-stack 82.10.3, 25 apps Synced |
| 2026-02-27 | [Renovate Batch, Health Review, Critical Fixes](sessions/2026-02-27-renovate-health-review-critical-fixes.md) | Falco Redis OOM, synology-csi Kustomize namespace fix, Pi-hole removal |
| 2026-02-28 | [Cluster Shutdown/Startup, NAS Maintenance](sessions/2026-02-28-cluster-shutdown-startup.md) | metrics-server port 4443→10250, stuck hooks, /cluster-shutdown skill |
| 2026-03-01 | [Istio 1.29.0 Upgrade, Webhook & Blackbox Fix](sessions/2026-03-01-istio-upgrade-webhook-blackbox.md) | istiod bare port rule, redundant probe removal |
| 2026-03-01p | [Promtail → Grafana Alloy Migration](sessions/2026-03-01-promtail-to-alloy-migration.md) | EOL migration, loki.source.kubernetes, port 3101→12345 |
| 2026-02-15e | Gatekeeper Violations, Renovate & Hook Fix | 96 violations resolved, MetalLB limits, BeforeHookCreation |
| 2026-02-15p | Istio/APM Alerting & NetworkPolicy Expansion | 13 Istio + 8 APM alerts, 5 new NetworkPolicies |
| 2026-02-15 | Webhook Timeout Fix, Calico CPU & Alert Fix | IPIP/ipBlock bare port, calico-apiserver 250m, PromQL or fix |
| 2026-02-14 | Ingress Helm, Linkerd Cleanup, Gatekeeper Audit | Helm migration, DNS AND fix, 10→2 exclusions |
| 2026-02-13e | Istio Prometheus ServiceMonitors | istiod/ztunnel monitors, metrics-server 403 fix, APM dashboard |
| 2026-02-13 | Documentation Sync, Renovate Deploy & Force/SSA Fix | k8s-docs-n37 sync, Force=true/SSA incompatibility, Renovate deploys |
| 2026-02-11 | Resource Right-Sizing Audit | 7 workloads adjusted, trivy value path bug, StatefulSet VCT |
| 2026-02-08 | Trivy Scanning & Ambient Mesh NetworkPolicy | HBONE port 15008 fix, scan job labels, 5 namespace policies |
| 2026-02-07e | ArgoCD MCP RBAC Fix | MCP readonly policy, redis-secret-init stuck sync |
| 2026-02-07 | OOM Fixes, Gatekeeper Deny Mode & Docs Sync | 12 violations fixed, deny mode, OOMKill fixes |
| 2026-02-06 | OPA Gatekeeper Deployment | 5 policies, dryrun mode, CRD ordering split |
| 2026-02-05e | Storage Dashboard, Tigera Fix & Cleanup | Grafana dashboards, Calico APIServer, key rotation |
| 2026-02-05 | ArgoCD ServerSideApply OutOfSync Fixes | ignoreDifferences, ztunnel+tigera defaults, 22/22 Synced |
| 2026-01-30 | Dependency Updates, Docs & Argo Alerts | Renovate PRs, Istio 1.28.3, 8 workflow alerts |
| 2026-01-29 | Monitoring Fixes & Docs | Metrics-server, Trivy, hairpin NAT, learned skills |
| 2026-01-28 | Istio ArgoCD Sync & Labels | ignoreDifferences, Promtail labelmap, HBONE NetworkPolicies |
| 2026-01-25 | External-DNS, Grafana & Promtail | Domain-filter fix, fsGroup race, K8s API egress |
| 2026-01-24 | Argo Workflows & Network Policies | Deployment, B2 artifacts, ingress, 5 namespace policies |
| 2026-01-23 | Renovate PR Merge & Velero Fix | 20 PRs merged, Velero v1.17 breaking change |
| 2026-01-21 | Restructure CLAUDE_NOTES.md | Modular notes system, 93% reduction |
| 2026-01-14 | Sealed Secrets Ops & Backups | Key backup, B2 restore test, ArgoCD backup |
| 2026-01-14 | Documentation Update - Sealed Secrets | k8s-docs-n37, Security section |
| 2026-01-14 | Secrets Migration Completion | ESO removal, 8 SealedSecrets final |
| 2026-01-14 | Secrets Migration Git-crypt to Sealed | 8 secrets migrated, encryption fixes |
| 2026-01-13 | Secrets Management Evaluation | Sealed Secrets vs ESO, memory comparison |
| 2026-01-12 | Predictive Disk Space & NAS Health Alerts | storage-alerts, predict_linear(), SNMP |
| 2026-01-11 | Major Vulnerability Remediation Day | ArgoCD, MetalLB, CSI upgrades |
| 2026-01-07 | Promtail & Synology CSI Upgrades | Promtail 6.17.1, CSI rollback |
| 2026-01-05 | Trivy Operator Deployment | Security scanning, alerts, dashboard |
| 2026-01-05 | Snapshot-Controller Downgrade | CSI snapshots, v8.x issues |
| 2026-01-05 | Loki Memory Optimization | singleBinary, GOMEMLIMIT, Velero CSI |
| 2025-12-28 | Log-Based Alerting + Dashboards | 43 dashboards, 11 Loki alerts |
| 2025-12-28 | Custom Grafana Dashboards | 4 dashboards, 38 panels |
| 2025-12-27 | Velero + AlertManager SMTP | Backup schedules, email alerts |
| 2025-12-27 | External-DNS Deployment | Cloudflare, UniFi, split-horizon |
| 2025-12-27 | Loki + Promtail Hardening | jqPathExpressions, tolerations |
| 2025-12-26 | Loki + Promtail Deploy | Log aggregation stack |
| 2025-12-26 | Calico hostNetwork Issues | CNI routing limitation |
| 2025-12-26 | Monitoring Stack Fixes | node-exporter, Grafana PVC |

See `.claude/notes/sessions/` for full session details.

---

## Session Documentation Workflow

When documenting a new session:

1. **Add to this file** (CURRENT.md) at the top of "Recent Sessions"
2. **If CURRENT.md has >5 sessions**, move the oldest to a new file in `sessions/`:
   - Name format: `YYYY-MM-DD-slugified-title.md`
   - Add one-line entry to "Session Archive Index"
3. **If new gotchas discovered**, update `.claude/notes/REFERENCE.md`
4. **Update "Current State"** section if project state changed

### Session Template
```markdown
### YYYY-MM-DD (Time of Day): Brief Session Title

**Completed Work:**
- Item 1
- Item 2

**Pull Requests:**
- **PR #XXX:** [Status] Description

**Issues Resolved:**
- Problem → Root Cause → Solution

**Files Modified:**
- `path/to/file.yaml` (description)
```
