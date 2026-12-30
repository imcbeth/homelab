# Homelab TODO & Improvements

## ✅ **Recently Completed** (December 2025 - March 2026)

### Infrastructure Fixes (January 2026)
- **Tigera Operator Migration** - Migrated Calico CNI to GitOps-managed Tigera operator (PRs #346-352, 2026-01-30)
  - Calico now managed by Tigera operator in calico-system namespace
  - ArgoCD Application with multi-source (operator from GitHub, Installation CR from homelab)
  - Typha topology spread constraints for node distribution
  - Established ignoreDifferences patterns for operator-managed resources
  - ArgoCD repo-server memory increased to 512Mi for large manifest generation
- **External-DNS Domain Filter Fix** - Fixed subdomain zone filtering (PRs #295-296, 2026-01-25)
  - Root cause: `--domain-filter=k8s.n37.ca` rejected the `n37.ca` Cloudflare zone
  - Solution: Use parent zone as domain-filter; ingresses specify exact hostnames
- **Grafana fsGroup Race Condition** - Fixed mount failure with Synology CSI (PR #298, 2026-01-25)
  - Root cause: SQLite journal file deleted during fsGroup recursive application
  - Solution: Added `fsGroupChangePolicy: OnRootMismatch` to podSecurityContext

### Secrets Management (January 2026)
- **Sealed Secrets Migration** - Migrated 8 secrets from git-crypt to SealedSecrets (2026-01-14)
- **External Secrets Removed** - Evaluation complete, Sealed Secrets chosen for simplicity (2026-01-14)
- **Secrets Directory Cleanup** - Removed 15 obsolete files, only ArgoCD bootstrap secret remains

### Backup & Disaster Recovery (January 2026)
- **Velero Backblaze B2 Migration** - Migrated from LocalStack to Backblaze B2 for production backups (2026-01-14, PR #239)
- **Velero CSI Snapshots** - Configured Velero to use CSI snapshots exclusively (2026-01-05)
- **snapshot-controller Fix** - Downgraded from v8.2.0 → v6.3.1 to resolve VolumeSnapshot failures (2026-01-05)
- **Loki Memory Optimization** - Implemented GOMEMLIMIT, ingestion rate limits, reduced memory usage from 474Mi → 232Mi (2026-01-05)

### Monitoring & Observability (December 2025)
- **SNMP Monitoring for Synology** - Deployed SNMP exporter, scraping NAS metrics (disk health, temperature, RAID status)
- **Node Exporter for Pi Cluster** - DaemonSet running on all 5 nodes, monitoring CPU, memory, disk, network
- **Log Aggregation** - Loki + Alloy deployed, 7-day retention, collecting logs from all pods on all nodes (including control-plane)
- **Prometheus Stack Fixes** - Fixed node-exporter scraping, Grafana PVC issues, cleaned up control plane monitoring
- **Control Plane Monitoring** - Re-enabled kube-scheduler and kube-controller-manager monitoring
- **ServiceMonitor Enablement** - Enabled metrics collection for Loki and Alloy

### DNS & Service Discovery
- **External-DNS Deployment** - Dual provider setup (Cloudflare + UniFi webhook) for split-horizon DNS (2025-12-27)
  - Cloudflare provider for public DNS records
  - kashalls/external-dns-unifi-webhook v0.7.0 for internal DNS
  - Automatic DNS record creation for Ingresses (argocd.k8s.n37.ca, grafana.k8s.n37.ca, localstack.k8s.n37.ca, workflows.k8s.n37.ca)
  - TXT registry for ownership tracking
  - **Fixed domain-filter for subdomain zones** (PRs #295-296, 2026-01-25) - Use parent zone (n37.ca) as domain-filter

### Documentation
- **Comprehensive Docs Site** - k8s-docs-n37 Docusaurus site with application guides
- **External-DNS Guide** - Complete documentation with dual provider setup and troubleshooting
- **Loki Application Guide** - Complete documentation for Loki + Alloy deployment
- **SNMP Exporter Guide** - Synology monitoring documentation
- **Troubleshooting Guides** - Monitoring stack and common issues documented

---

## 📋 **Open items from 2026-11-15** — worked as a list

Everything left open by the 2026-11-15 sessions (see CURRENT.md), plus anything
found while working them. Each item says what closes it.

| # | Item | Status |
|---|------|--------|
| O1 | **Sensors break after any EventBus restart.** JetStream's `js-data` is an emptyDir, so a restart wipes each sensor's K/V bucket; sensors create it only at startup and loop on `nats: bucket not found` until restarted (2026-11-15, after #1156). Closes when the bucket survives a restart, or a stuck sensor is detected. | ✅ **closed** — #1170 (alert) and #1171 (2Gi persistent JetStream) merged. Proven 2026-11-15 16:15: `eventbus-default-js-0` deleted, both sensors lost NATS for ~20 s (DNS `no such host` while the pod restarted), then "Successfully located K/V store" and re-subscribed **without a restart**; 0 `bucket not found` lines |
| O2 | **Argo CD reported two WorkflowTemplates `Synced` while live still had `alpine/git:v2.54.0`** after #1153; hard refresh did not change it, a manual sync applied it. Closes with a root cause, or a check that catches it. | ✅ **closed** — upstream argo-cd#27625 (atomic `spec` in argo-workflows' minified CRDs); #1169 merged and the Application applied (`IncludeMutationWebhook=true`, Synced/Healthy). Live drift test: OutOfSync in 5 s, self-healed in 16 s |
| O3 | **`manifests/base/argo-events/webhook-ingress.yaml` was never applied** (not in the kustomization since 2026-05-31). GitHub delivers via the Cloudflare tunnel, so it is dead config. Closes when deleted. | ✅ **closed** — #1168 merged |
| O4 | **Replace ingress-nginx** (retired upstream; v1.15.1 final). Full entry in Tier 2 below. Closes with a chosen replacement and a cutover runbook; the migration itself is a separate project. | ✅ **closed** — ingress-nginx is gone (2026-11-15). Phase 0 (#1180, #1181, #1183), Phase 1: all ten LAN hosts on lan-gateway (10.0.10.11) — falco, localstack, grafana, argocd, registry, oauth, workflows, status, flink, lifeonabike.ca LAN path (#1186-#1210). Phase 2 (#1213): values, Application, NetworkPolicy, alerts and quota removed, the ingress-nginx rule dropped from 12 namespaces' policies (verified by parse against originals); Application and namespace deleted by hand, 10.0.10.10 freed; leftovers in #1211 (trivy registry egress), #1214 (dead 10254 egress). All 38 apps Synced+Healthy, every host answers through DNS. **Incident:** grafana unreachable on the LAN ~18:59-21:53Z (HBONE allowlist, #1194; usage-limit pause), localstack same (#1195), argocd SLO probe 22:02-22:07. Follow-ups: gateway-equivalent alerts for the removed nginx rules (5xx rate, latency); argocd `server.insecure` to drop the DestinationRule. **Follow-ups done 2026-11-16:** gateway dashboard + PodMonitor (#1215), gateway alerts replacing the 7 nginx rules (#1216), argocd-server insecure mode, DestinationRule removed, h2c port keeps native gRPC working (#1217; ~1.5 min of 307s during rollout) |
| O5 | **Chaos Mesh `network-delay-loki` run** (first on 2.8.8). Issue "Check the 2026-11-18 Chaos Mesh network-delay-loki run" stays open. Closes when a weekly run is clean: `AllRecovered=True`, every record inj=1 rec=1 including loki-0. | ✅ **closed 2026-11-28** — the 2026-11-25 10:00Z run (`network-delay-loki-4gj67`) was clean: `AllRecovered=True`, all five records inj=1 rec=1 including loki-0. Chaos Mesh then went to 2.8.9 on 11-28; its cert Secrets were rewritten at 12:13:39Z and every chaos-mesh pod started after that, so no daemon restart was needed (0 x509 errors in the daemon logs) |
| O6 | **`ArgoWorkflowFailed` firing** from the 2026-11-15 06:00 health check, which ran mid-upgrade. Closes when the 2026-11-16 run passes and the alert resolves. | **closed 2026-11-16** — `cluster-healthcheck-1794830400` ran 12:00:00–12:00:41Z (06:00 MST is 12:00Z, not 13:00Z) and Succeeded, all five checks OK. Alertmanager shows only Watchdog active; `ArgoWorkflowFailed` has resolved. 0 ztunnel policy rejections in the 2h window. The run passed, so it never POSTed to Alertmanager — the #1220 `sa/cluster-healthcheck` → 9093 rule is covered by the O8 test Job (AM-OK), not by this run. CronWorkflow totals are 90 succeeded / 118 failed (cumulative, mostly historical). |
| O7 | **Orphaned `uptime-kuma-metrics-token` in the `uptime-kuma` namespace** *(found 2026-11-15 by an audit of files no kustomization references)*. Created by #587, superseded the same day by #589 (moved to `default`), never deleted. Untracked by Argo CD, mounted by nothing, one key `token` from the old Bearer-auth setup. Repo file removed in #1168; the cluster objects need deleting by hand (`kubectl delete sealedsecret,secret -n uptime-kuma uptime-kuma-metrics-token`) and the old token checked/revoked under Uptime Kuma → Settings → API Keys. | ✅ **closed** — repo file removed (#1168), cluster copy deleted 2026-11-15. Uptime Kuma has exactly one API key ("api key for alerts", created 2026-04-25 00:13 — the evening of 2026-04-24 in Edmonton, i.e. #587), and it is the one the live Basic-auth scrape uses (#861 changed the auth method, not the key). So the orphan was a second copy of the live key, not a stale key: deleting the copy was the fix, and the key must NOT be revoked. Scrape `up{job="uptime-kuma"}` = 1 |
| O8 | **In the 11 ambient namespaces, NetworkPolicy application-port rules do not restrict meshed-to-meshed traffic** *(found 2026-11-15)*. HBONE arrives on 15008 and ztunnel delivers inside the destination pod, so only the 15008 rule is evaluated — and all 11 admit 15008 from **anywhere**. There are 0 Istio AuthorizationPolicies. Proven: from meshed `default/prometheus`, NATS 4222 and monitoring 8222 in `argo-events` answered (both restricted to argo-events itself), while a non-meshed control (cert-manager 9403, not admitted) timed out. Exposed: Prometheus/Alertmanager/Grafana, Loki, localstack S3, NATS (password-protected), Kafka. **Needs a decision before changing anything** — a missed source breaks mesh traffic cluster-wide. Options, staged: (1) restrict each namespace's 15008 rule `from` to the source namespaces its other rules already admit (namespace-level control, pure NetworkPolicy); (2) add Istio L4 AuthorizationPolicies for port-level control, enforced by ztunnel. Docs currently describe this backwards (k8s-docs-n37 "Dual Rules Required"). | ✅ **closed** 2026-11-16 — port-level AuthorizationPolicies in all ten meshed namespaces with inbound callers: unipoller, argo-events, default, loki, trivy-system (#1218), localstack, kafka, strimzi-system, flink-demo, argo-workflows (#1221). Re-audit found the caller query (`increase(...[30d]) > 0`) dropped short-lived pods; redone with `count_over_time`, which found the daily healthcheck -> Alertmanager missing from default (#1220, fixed before its next run). End-to-end check: event -> Kafka -> Flink -> localstack S3 with no policy rejections. flink-operator has none: its pod is not meshed (`dataplane-mode: none`), so ztunnel would not enforce one |
| O9 | **argo-events pods run with no securityContext** *(found 2026-11-15)*: both sensors tripped PodSecurity `restricted` warnings on restart (privilege escalation, capabilities, runAsNonRoot, seccomp), and the EventBus StatefulSet sets no pod or container securityContext at all, so it would fail the same checks. The namespace warns, does not enforce. Closes when EventBus `containerTemplate`/`securityContext` and the Sensor templates set them, or the exception is recorded. | ✅ **closed** — #1177 (sensors + EventSource) and #1179 (EventBus) merged. EventBus runs as 65534 with 0 restarts and no permission errors; NATS restored both K/V streams from the existing PVC (fsGroup re-owned it, no reset needed) and `/jsz` matched the baseline exactly (3 streams / 2 consumers / 6 msgs / 506 B); both sensors located their K/V stores |
| O10 | **Three NetworkPolicies admitted Prometheus from a `monitoring` namespace that does not exist** *(found 2026-11-15 while computing O8 allowlists)*: argo-workflows 9090, trivy-system 8080, unipoller 9130. Prometheus is in `default`; the scrapes worked only through the O8 gap. Closes when corrected and the audit script can catch it again. | ✅ **closed** — #1173 merged; `scripts/networkpolicy-port-audit.py` now flags MISSING-NAMESPACE (self-tested) and the live run is clean |
| O11 | **Loki fails ~6,600 outbound connections a day to destinations outside the mesh** *(found 2026-11-15 while baselining O8's alert)*: `istio_tcp_connections_failed_total{source_workload="loki", destination_workload_namespace="unknown"}`, 101k in 14 days, in 1,331 of 1,344 fifteen-minute windows. alloy shows ~125/day of the same. Suspect Loki's usage reporting to stats.grafana.org blocked by egress (`analytics.reporting_enabled`), unconfirmed. Closes when the destination is identified and the failures stop or are explained. | ✅ **closed** — #1176 merged; failures from loki and alloy to stats.grafana.org went from ~10/min to 0 after the 17:15 restart |
| O12 | **cert-manager's DNS01 self-check cannot see Cloudflare** *(found 2026-11-15 when the lan-gateway falco certificate would not issue)*. It queries `1.1.1.1:53`/`8.8.8.8:53`, but the home router intercepts outbound port-53 DNS and answers `*.k8s.n37.ca` from its local zone: from a pod, `_acme-challenge.falco.k8s.n37.ca` TXT → NXDOMAIN, while Cloudflare (DoH) has it. Renewals still worked 2026-10-21; next due argo-workflows **2026-11-20**, falco-ui 11-26, flink-demo 11-27, lifeonabike.ca 11-29 — all would hang. Closes when the self-check works and a certificate issues. | ✅ **closed** — #1188 merged and applied 18:29Z; ~70 s later the stuck challenge validated and `falco-k8s-n37-ca-gw` issued (Let's Encrypt, valid to 2027-02-13). No DoH errors in cert-manager. Upcoming renewals (from 2026-11-20) use the same path |
| O13 | **flink-demo's PreSync hook was refused by PodSecurity restricted** *(found 2026-11-15 when a sync could not prune the last Ingress)*: `localstack-flink-setup` had no securityContext in a namespace that enforces restricted, so every flink-demo sync hung on it. | ✅ **closed** — #1212 (UID 1001, caps dropped, RuntimeDefault); stuck sync terminated, new sync Succeeded |
| O14 | **kafka-to-s3 Flink job FAILED since 2026-08-15** *(found 2026-11-16 by O8: flink-demo had no callers in 30 days)*: a TaskManager became unreachable and, with checkpointing off, Flink's restart strategy is none. A redeploy would also have been refused by PodSecurity restricted (enforced since #1086). | ✅ **closed** — #1219: exponential-delay restart strategy, restricted securityContext, restartNonce; STABLE/RUNNING, end-to-end write to S3 verified |
| O15 | **Uptime Kuma ArgoCD monitor must be edited in the UI** after #1217 (argocd-server serves plain HTTP now): set its URL to `http://argocd-server.argocd:80/healthz`. The git baseline already says so, so the drift detector flags it until then. | ✅ **Closed** — the user changed it on 2026-11-15; confirmed 2026-11-17 from kuma.db (read-only): monitor 1 "ArgoCD" is `http://argocd-server.argocd:80/healthz`, active, 1625 UP heartbeats since 2026-11-16 03:32Z, one DOWN (02:55Z, during the server.insecure switch) and one PENDING (11-17 10:04Z), none during the argocd-server mesh rollout |
| O16 | **Phase 1 dropped two things ingress-nginx had** *(found 2026-11-16 while writing the docs)*: (a) the gateway ran **1 replica, no PDB**, where nginx had run 2 replicas with required anti-affinity and a PDB since 2026-11-06; (b) nginx's controller-wide **security headers** (HSTS 1y + includeSubDomains, X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy, X-Powered-By hidden), which the replacement runbook said to carry over. falco, status and registry returned none of them. The TLS 1.2+ floor did carry over (Envoy default; a TLS 1.1 handshake fails). Closes when both are merged and verified. | ✅ **Closed 2026-11-17.** #1222 and #1223 merged 2026-11-16 23:21Z; Argo CD Synced+Healthy at 1db4f80. Two gateway pods on node01 and node03, PDB `lan-gateway-istio` minAvailable 1 (1 allowed disruption). All 11 hosts return the 5 headers, X-Powered-By gone. registry `/v2/` 200 and argocd gRPC reach the backend. A probe loop while deleting one pod is left for the user (cluster deletes are theirs) |
| O17 | **gateway → argocd-server is plaintext since #1217** *(found 2026-11-16)*. #1217 assumed that hop ran "inside HBONE mTLS", but `argocd` is not ambient: ztunnel logs nothing for the argocd-server pod IP, and the gateway pod is `dataplane-mode: none` (Envoy speaks HBONE only to ambient destinations: default, argo-workflows, flink-demo, localstack). Under nginx the hop was HTTPS. Session tokens and UI/API traffic cross the pod network unencrypted between nodes. The `argocd-route.yaml` comment repeats the wrong premise. Closes when the hop is encrypted again. | ✅ **Closed 2026-11-17.** argocd-server alone is meshed (pod label via `server.podLabels`); the controller, repo-server, redis and dex stay out so Argo CD can deploy a fix when the mesh is broken. #1224 and #1225 merged 12:12-12:13Z. Verified: ztunnel shows argocd-server HBONE and every other argocd pod TCP; lan-gateway → argocd-server connections are `mutual_tls` as `istio-system/sa/lan-gateway-istio`; UI and /healthz 200; native gRPC and grpc-web reach v3.6.1; Uptime Kuma path 200 (plaintext, allowed); all argocd scrape targets up; 38/38 apps Synced/Healthy; no ztunnel RBAC denials. Break-glass steps in k8s-docs-n37 #137 (DR service-mesh section) |
| O18 | **Leftover nginx-era state outside the gateway** *(found 2026-11-16)*: `lifeonabike/lifeonabike-ca-tls` Certificate (`manifests/base/lifeonabike/certificate.yaml`), whose only consumer was the removed Ingress (the gateway uses `istio-system/lifeonabike-ca-gw`); lifeonabike-agent's diagnose prompt (`internal/sre/diagnose.go`) still describes "an ingress-nginx Ingress with ... secret lifeonabike-ca-tls", its cert-expiry alert says to check the Certificate in namespace lifeonabike, and `doh.go` cites 10.0.10.10; zot `values.yaml` comments mention ingress-nginx. Closes when they are removed or reworded. | ✅ **Closed 2026-11-17.** homelab #1226 merged: Certificate and owner-referenced Secret gone, LAN site 200 on the gateway cert, zot Synced/Healthy, no Ingress objects left. lifeonabike-agent #9 merged: build Succeeded, agent running version 12eb6b6, no lifeonabike alerts firing |
| O19 | **Daily cluster healthcheck fails open** *(reported by the user 2026-11-17: it said "all 26 apps" with 38 deployed)*. The 26 was a hardcoded string, but every check turned a kubectl error or empty list into OK, and the Gatekeeper check listed CRDs (forbidden to its SA), so it always reported 0 violations. Real violations were 0 (5 constraints), so nothing was missed. Closes when the fail-closed checks are merged and a run shows real counts. | ✅ **Closed 2026-11-17.** #1227 merged; a run submitted from the CronWorkflow (cluster-healthcheck-c58gf) Succeeded with `all 38 apps`, `174 pods`, `11 PVs`, `all backups Completed`, `0 violations across 5 constraints` |
| O20 | **nginx2root** (https://nginx2root.com/, reviewed 2026-11-18): five nginx CVEs (CVE-2026-123007 / -123633 HTTP/2, -121810 HTTP/3, -123634 resolver+mirror, -113425 mail), fixed in 1.31.9, chained with an unpatched Linux SCTP bug (since 4.15) to root on the host. Closes when every nginx is 1.31.9+ and the SCTP decision is made. | ✅ **closed 2026-11-19.** lifeonabike `web` now runs **nginx 1.31.9** with `http2 off;` (#32, build `lifeonabike-build-krgz8` Succeeded, pods 00:12–00:13Z, both public hosts 200 + /healthz ok). SCTP blocked on all 5 nodes (`/etc/modprobe.d/disable-sctp.conf`, docs #138 merged). Earlier analysis: ingress-nginx is gone (2026-11-15), so lan-gateway (Envoy) is not affected. The only nginx in the cluster is lifeonabike `web`: **1.27.5**, public via the Cloudflare tunnel, but its config reaches none of the CVEs (plain HTTP/1.1 on 8080, no http2/quic/mirror/resolver/proxy_pass/mail). Pod is non-root 101, no privilege escalation, caps dropped. Nothing speaks HTTP/2 to it (cloudflared `http://`, Service port `http`, no appProtocol). **lifeonabike.ca #32** bumps to `nginx:1.31.9-alpine` and sets `http2 off;` (nginx -t ok on arm64). #32 merged 23:53Z but **not yet deployed**: the `lifeonabike-build` sensor had stopped fetching after the 11-15 EventBus restart (O21); restarted, webhook redelivery pending. Then confirm `nginx -v` 1.31.9. **Nodes:** kernel 6.8.0-1065-raspi on all 5, `sctp` not loaded and not blacklisted, so an unprivileged socket can still autoload it. **Done 2026-11-18:** `/etc/modprobe.d/disable-sctp.conf` (`install sctp /bin/false`) on all 5 nodes; no SCTP users (Services, pods, NetPols, Calico, open sockets); conntrack/IPVS SCTP are built in. Unprivileged SCTP `socket()` now fails with EPROTONOSUPPORT. Documented in k8s-docs-n37 #138 (installation guide). The test left `udp_tunnel`/`ip6_udp_tunnel` loaded (modprobe loads sctp's dependencies before `/bin/false`): unused, harmless, gone on reboot. Synology DSM also runs nginx (LAN only): check DSM updates. |
| O21 | **`lifeonabike-build` sensor stopped fetching after the 2026-11-15 EventBus restart** *(found 2026-11-18, deploying #32)*. Its last log line was 11-15 17:32 "started subscribing"; its JetStream consumer `group-2163350745` had `num_waiting: 0` and had never delivered anything, while the agent sensor's had 1. Nothing alerted, and the first site push since 11-08 just did not build. Also seen: NATS `[WRN] Filestore [default] indexCacheBuf corrupt record state` at 2026-11-18 17:32, and the `default` stream now starts at seq 1. Closes when the cause is understood and a stalled sensor (consumer with no waiting pull) alerts. | **open — happened again 2026-12-16, fixed 2026-12-30; cause still unknown.** **2026-12-16 21:15Z:** the EventBus restart for argo-events chart 2.4.30 (#1310) was a clean SIGTERM shutdown, with NATS 2.10.29 before and after. On start every stream logged `Stream state magic and version mismatch` / `corrupt state file`, and neither durable consumer on `default` loaded: `error creating store for consumer: cipher: message authentication failed`. Both lifeonabike sensors failed to subscribe every 5s for 14 days. Nothing was missed: no pushes to either repo since 12-16. The #1230 alerts were blind to it because a missing consumer has no `num_pending` series, so #1368 adds `EventBusConsumersMissing` (consumer count on `default` below the number of sensor Deployments). **Fix (2026-12-30):** a Job with `natsio/nats-box` (client-auth secret plus `ca-cert` from `eventbus-default-js-server` as `NATS_CA`, `workingDir: /tmp`) ran `nats stream rm default -f`, then `nats stream add default --config` with the config saved from `:8222/jsz?config=true`. The stream was empty. The sensors recreated both consumers within 20s. Both incidents followed an EventBus restart, so check the consumer count after every argo-events upgrade. **Earlier:** The real fault was NATS, not the sensor: after the 17:32Z filestore warning the `default` stream read `first_seq 1, last_seq 0, messages 0`. Publishes were acknowledged ("Succeeded to publish") and then lost. Fixed 2026-11-19 00:07Z by deleting `eventbus-default-js-0` (user): NATS rebuilt the index, and a webhook redelivery of c5a5eaa built and deployed. The agent build path was equally broken from 17:32Z. **2026-11-20:** both planned alert signals were wrong when replayed against Prometheus (ServiceMonitor data since 11-17): `num_waiting` flips 0/1 every 20-80 min on *healthy* consumers, and an empty stream normally reads first = last + 1, so `last_seq < first_seq` cannot see it. PR #1230 alerts instead on `last_seq` going backwards (backtested: fires 17:45Z 11-18), pending messages for 15m, and absent metrics. Closes when #1230 is merged and loaded, and the corruption's cause is understood or ruled out (PVC/iSCSI? the 11-15 restart?). Gotcha: `gh api ... -q '.id'` rounds 19-digit delivery IDs; use the raw JSON. Redelivery needs `admin:repo_hook` (granted 2026-11-18). |
| O22 | **No local-registry image had ever been vulnerability-scanned** *(found 2026-11-19, investigating `HighVulnerabilitiesIncreased`)*. Every scan of a `registry.k8s.n37.ca` image (lifeonabike web and agent, flink-demo, external-dns, its UniFi webhook, bitnami/kubectl) failed with "connection reset by peer"; ztunnel showed 10 s connect timeouts with 0 bytes sent. The trivy-system egress rule allowed the gateway's LoadBalancer IP `10.0.10.11/32`, but kube-proxy DNATs that to a gateway pod IP before Calico evaluates egress, and the pod IP is in the excluded `192.168.0.0/16`. Failing since at least 2026-11-01 (ingress-nginx's `10.0.10.10/32` rule had the same flaw; #1211 only changed the address). The alert itself was a false positive: the istio-cni/ztunnel 1.30.8 reports were missing 11-17 19:40Z to 11-18 07:30Z, so their 12 Highs counted as new a day later. | ✅ **closed 2026-11-20** — #1229 merged (egress by lan-gateway pod selector); after a trivy-operator restart (user) reports appeared within a minute: lifeonabike web 0/0/0, agent 0/0/0, external-dns 0 High, webhook 0, bitnami/kubectl 2 High. 0 registry errors since. flink-demo split out as O23. `HighVulnerabilitiesIncreased` re-fired (+7) for the newly counted findings, as expected |
| O23 | **`flink-demo:1.0.0` still has no VulnerabilityReport** *(found 2026-11-20)*. The scan now reaches the registry, then Trivy stops: "By default, only Linux amd64 images are supported for scanning." Probably pushed as an image index with only an arm64 entry (the other local images scan fine); not verified. Closes when the image has a report: set Trivy's platform to linux/arm64, or push flink-demo as a single-platform manifest. **2026-11-21:** the image was also stale: Renovate moved the Dockerfile to Flink 2.3 in PR #784 and nobody rebuilt, so 1.0.0 still ran Flink 1.20.4 on Temurin 17.0.19 (April). Fix: Dockerfile back on `apache/flink:1.20.5-java17` with Temurin 17.0.21 copied in, Renovate capped at 1.20.x, and an in-cluster `flink-demo-build` workflow (Kaniko on arm64, so a single-platform image, then the image-gate scan) replacing the laptop `build-and-push.sh`. **Then (same day):** the in-cluster build worked (Kaniko peak 1085 MiB of 2 GiB) and the new image-gate blocked it: pyarrow 11.0.0, CVE-2023-47248 (critical, fixed 14.0.1), pinned by PyFlink 1.20 → apache-beam<2.49 → pyarrow<12, so unfixable on 1.20 (1.0.0 has it too). Decision: move to Flink 2.2 (the newest the operator accepts, v2_2): PyFlink 2.2.1, pyarrow 16.1.0, Kafka connector 5.0.0-2.2, Ubuntu 24.04. Local gate run: 3 critical (none fixable) / 98 high, down from 17 / 452. **Later (same day):** flink-demo:2.0.0 (Flink 2.2) passed the image-gate in-cluster and runs both pipelines on v2_2 (15 records file -> Kafka -> S3). trivy-operator now gets past the platform error but its scan job fails mid-layer: `failed to copy file to temp: stream error: stream ID 13; INTERNAL_ERROR; received from peer` on a 543-567 MiB layer pulled via registry.k8s.n37.ca (lan-gateway). The gate pulls the same image from Zot's ClusterIP and succeeds. lan-gateway has no access log; route timeouts are off. | ✅ **closed 2026-12-30** — #1366 (zot `http.writeTimeout: 10m`). After the merge, the 4 MB/s-capped pull completed in 144s via both paths (597,320,755 bytes), and flink-demo:2.0.2 has a VulnerabilityReport: 0 critical, 2 high. Its first report (12-29 19:05Z) predates the fix: a retry that happened to finish inside 60s, which is also how 2.0.1 was scanned. Cause: not the gateway: zot's server command defaults `writeTimeout` to 60s (since v2.1.17), a deadline for the whole response. Trivy streams and analyses layers, so a 569 MiB layer took longer than 60s. The lan-gateway counted 6 zot responses flagged `UPE`, all ending at 60-62s, one per failed scan of flink-demo:2.0.2. curl capped at 4 MB/s was cut at 62s both via the gateway (HTTP/2, exit 92) and via the ClusterIP (HTTP/1.1, exit 18); uncapped it took 40s, which is why the image-gate never hit it. |
| O24 | **All 5 nodes need a reboot** *(found 2026-11-20, pre-Renovate check)*. unattended-upgrades installed `linux-image-6.8.0-1068-raspi` and `libc6` on 2026-11-13/14; every node still runs 6.8.0-1065 (up 3w4d). Procedure: `runbooks/weekend-ubuntu-kernel-reboot.md` (rolling, ~2 h, not on a Wednesday). Better before or after the Renovate batch than during it, so a failure has one cause. The SCTP block (`/etc/modprobe.d/disable-sctp.conf`) survives a reboot. | ✅ **closed 2026-11-22** — applied during the NAS-patch shutdown: apt upgrade on all five after the drain (15 packages each, k8s packages held, no `linux-firmware`; boot partition checked against the 1068 kernel before power-off). All five came back on 6.8.0-1068-raspi with no reboot-required, SCTP block intact, 38/38 Synced+Healthy, 108/108 targets |
| O25 | **Istio 1.30 reaches end of life on 2026-12-16, and Renovate could not see a newer release** *(found 2026-11-20, planning 1.37)*. Our three Istio Applications pull from `istio-release.storage.googleapis.com/charts`, which stops at 1.30.8; Istio now publishes to `blob.istio.io/istio-release/charts` (1.31.0-1.31.4, 1.32.0). The Dependency Dashboard showed `istiod 1.30.8` with no update, so the EOL would have passed with no PR. Istio 1.31 and 1.32 now support k8s 1.37, which lifts the 1.37 blocker. Closes when Istio runs 1.31.4 (repo switch first, then the bump; Phase 2 of `runbooks/k8s-1.37-upgrade.md`). | ✅ **closed 2026-11-28** — charts moved to blob.istio.io at 1.30.8 (#1273; identical tarballs, no pod restarts), then 1.31.4 (#1274) with `PILOT_AUTO_SEND_UNHEALTHY_ENDPOINTS=false` to keep 1.30's endpoint behaviour. Images now from docker.io/istio. Control and data plane 1.31.4 (7 proxies), 108/108 targets, all LAN hosts and lifeonabike.ca answering. Renovate groups the four charts as `istio`, capped `<1.32`; 1.32 is a later, separate step (1.31 supported to ~2027-03) |
| O26 | **The 100Gi lifeonabike photo inbox has no backup in the cluster** *(found 2026-11-21, docs audit)*. `lifeonabike-inbox` is a static NFS PV from the NAS (Retain, RWX). `velero-daily-critical-pvcs` covers the `lifeonabike` namespace, but it takes CSI snapshots only (`defaultVolumesToFsBackup: false`) and CSI cannot snapshot an NFS volume: the 2026-11-21 02:00 backup took 7/7 snapshots, none of them the inbox. The photos are only as safe as the NAS share. Options: a Synology snapshot or Hyper Backup task for that share (simplest, NAS-side), or Velero file-system backup for that one volume. | **open, lower risk** (2026-11-22). The inbox is staging only: published photos and the photo index are committed to the lifeonabike.ca repo, so only photos not yet published are exposed. Remaining choice: a Synology snapshot schedule on the share, or accept the risk and close |
| O27 | **Three images carry most of the critical CVEs in the weekly compliance report** *(found 2026-11-22, compliance-reporter test run)*. `localstack/localstack:4.14.0` (25 critical), `bitnami/kubectl:latest` (20 critical; used in 5 manifests: compliance-reporter, falco values, flink-demo localstack-setup job, backup-validation and cluster-healthcheck workflows) and `argoproj/argo-events:v1.9.11` (7 critical, three pods). `bitnami/kubectl:latest` through the mirror is unpinned and may be stale; Bitnami's free images are no longer maintained. 2026-11-28: `ImageCriticalVulnerabilitiesHigh` (firing since 11-22 for bitnami/kubectl, reported as 60) now counts each running image once: 20. Closes when each is upgraded or replaced (a pinned, maintained kubectl image), or the remaining CVEs are accepted with a reason. | **open — localstack only; needs a decision.** bitnami/kubectl was replaced by alpine/k8s 1.37.4 (#1339, 12-19), and argo-events is now v1.9.14 (1 critical). localstack 4.14.0 (25 critical; exempt in the alert) has two users: the Argo Workflows artifact repository (archived logs, 181 objects / 2.4 MB) and flink-demo `kafka-to-s3` output. Options (2026-12-30): a small maintained S3 server in-cluster; Backblaze B2 for both; drop `archiveLogs` (Loki has the logs) and write Flink output to a PVC; or accept |
| O28 | **Velero 1.19 is out, but our chart and AWS plugin are not ready for it** *(found 2026-11-29, Renovate #1279)*. #1279 bumps only the image (v1.18.4 → v1.19.0). The 1.19 upgrade guide requires the new CRDs first; the newest chart (12.2.5) ships the 1.18 CRDs and we run `upgradeCRDs: false`. 1.19 is paired with velero-plugin-for-aws v1.15 (1.18 with v1.14); we are pinned to v1.13.2 because v1.14+ sends `x-amz-tagging`, which Backblaze B2 rejects (every backup failed, 2026-07). Our exposure to the other 1.19 breaking changes is nil: no restic/node-agent (`deployNodeAgent: false`), no BSL `credentialsFile`, CSI snapshots only. Closes when a chart with appVersion 1.19 is out and a plugin version is confirmed to work against B2 (test one backup to a scratch bucket/prefix), or the pin is replaced with a config that disables tagging. **2026-12-05:** #1279 was merged by mistake and reverted in #1297; Velero ran v1.19.0 for ~10 min with no backup in that window, now back on v1.18.4. A Renovate rule now caps `velero/velero` below 1.19, so the PR cannot come back; remove that rule as part of closing O28. | **open — held by a Renovate cap.** Checked 2026-12-30: newest chart 12.2.6 still ships Velero 1.18.2; plugin v1.15.0 has a `tagging` option, default empty |

## 🧭 **Next Up** — reviewed 2026-09-10

Ordered by value, not by section. The reasoning matters more than the order,
so it is written down rather than implied.

### Tier 1 — before building anything else

- [ ] **Let the new machinery prove itself unattended.** Three components shipped
      on 2026-09-10 and **none has completed an unsupervised scheduled run**:
      `uptime-kuma-monitor-drift` (first real run 06:40 on the 11th),
      `velero-restore-validator` (1 Oct), `pvc-writability-prober` (running
      continuously). Every one of them needed 2-4 corrections that only appeared
      when run. Stacking more on top before they have run once repeats the
      pattern with components that delete pods. **Cost: nothing. Just wait.**

- [ ] **Roadmap hygiene — this list is misleading in two places.** Both look
      open and are substantially done:
      - *"Automated testing pipelines for infrastructure changes"* — `.github/workflows/validate.yml`
        runs 14 pre-commit hooks on every PR (kubeconform, kustomize-build,
        prometheusrule-label, gitleaks, yamllint) and was exercised ~20 times today.
      - *"ARM64 container image build workflows"* / *"Build and deployment
        automation for ARM64 custom containers"* — `lifeonabike-build` does
        git-clone → kaniko-build → rollout-restart on ARM64 today.
      Both sit under the Argo Workflows phase list, so the *workflow form* may
      still be wanted — but leaving them unqualified invites rebuilding what
      already runs. Same trap as the Trivy items, already annotated.

- [x] ~~**On-call procedures and escalation paths**~~ — **DROPPED 2026-09-10.**
      The owner is the only on-call, 24/7, and no application here has an
      urgency that an escalation path would serve. Escalation procedures for a
      single-operator homelab are ceremony. The alert annotations already carry
      the "what do I do about this" detail where it matters, which is the part
      that had real value.

### Tier 2 — the substantive build

- [ ] **Auto-remount backstop controller** *(already on the list, now unblocked)*.
      `pvc_writable` exists as of PRs #940-943. **Decide the coverage question
      first:** driven off `pvc_writable == 0` it silently will not cover grafana,
      loki or zot — distroless, unprobeable — which are exactly the third-party
      charts whose probe specs cannot be edited, i.e. the ones a backstop is most
      needed for. Either close that gap first (ephemeral debug containers with
      volume mounts, a materially larger build) or accept partial coverage
      explicitly and say so in the manifest.

- [ ] **Decide the fate of `velero-backup-validation`.** The CronWorkflow is
      SYNTHETIC — it round-trips a ConfigMap it creates itself and never touches
      a PVC, which is how it coexisted with a 135-day unbacked-up volume. Its
      OOMKill was fixed on 2026-09-09 but it has not run since
      (`lastScheduledTime: 2026-09-01`). `velero-restore-validator` now covers
      the real case. Options: keep it as a cheap control-plane check, or delete
      it as redundant. Leaving an unverified validator running is the worst of
      the three.

- [x] **Replace ingress-nginx** *(added 2026-11-15; done 2026-11-15, see O4)*. The project was retired
      upstream; controller v1.15.1 (2026-03-19) is the final release and still
      carries the CRITICAL CVEs Trivy reports, so there is nothing left to
      upgrade to. It fronts every public and SSO-protected route (10 Ingresses,
      LoadBalancer 10.0.10.10). **Size the migration by its annotations, not its
      Ingress count** — live usage on 2026-11-15:
      `limit-rps`/`limit-connections` 7, oauth2-proxy `auth-url`/`auth-signin`/
      `auth-response-headers` 5, `backend-protocol` 4, proxy timeouts 3,
      `ssl-redirect`, `server-snippets`, `rewrite-target`, `proxy-body-size` 1
      each. The auth trio and the snippet are the hard part; each candidate
      (Gateway API via Istio — already deployed in ambient mode — or Envoy
      Gateway, Traefik) needs a story for forward-auth to oauth2-proxy before it
      is chosen. **Plan:** `runbooks/ingress-nginx-replacement.md` (2026-11-15)
      — recommends Istio Gateway API on the existing istiod, Phase 0 prototype
      on falco.k8s.n37.ca behind a second MetalLB IP, then per-host cutover.

### Tier 3 — worth an explicit decision, probably "no"

These have sat on the roadmap without motion. For a 5-node homelab they look
like aspiration rather than need, and saying so is more useful than carrying
them indefinitely:

- ~~**Multi-cluster ArgoCD / multi-cluster workflow support**~~ — **DECIDED: no
  (2026-09-10).** Nice to have, but this is a homelab; there is no dev/staging
  cluster and no plan for one. Both items were conditional on a cluster that is
  not coming.
- ~~**Evaluate Tekton**~~ — **DECIDED: no (2026-09-10).** Argo Workflows already
  covers the need — `lifeonabike-build` runs git-clone → kaniko-build →
  rollout-restart on ARM64 today. Tekton would be a second CI engine on Pi
  hardware, and the roadmap entry itself noted its higher resource usage. The
  only argument was learning an alternative model, which is thin against a
  permanent resource cost when the Argo model is already understood.
- **Evaluate Gitea vs GitLab** — GitHub is working and is not a bottleneck.
- ~~**Load testing framework / performance regression testing**~~ — **DECIDED:
  no (2026-09-10).** This is a learning/test cluster. No workload has a
  performance SLO anyone is defending, so a regression suite would measure
  nothing that matters and add maintenance.
- **The four DNS items** — expanded 2026-09-10 so they can be decided
  individually rather than as a block. Current state: external-dns runs three
  providers (cloudflare, unifi, unifi-webhook), manages 10 Ingress hostnames,
  and there are **0 DNSEndpoint CRs**. CoreDNS is 2/2.

  | Item | Assessment |
  |---|---|
  | *Custom DNS records for internal services* | **The only one with substance.** external-dns supports the `DNSEndpoint` CRD, and none are in use — every record today is derived from an Ingress. This would let arbitrary A/CNAME records be declared in git (e.g. the NAS at `10.0.1.204`, the UDR, PDUs) instead of living in UniFi's UI as unmanaged state. That is the same class of gap as the Uptime Kuma monitors. |
  | *DNS-based service discovery patterns* | CoreDNS already does in-cluster service discovery natively. This reads as a topic to read about, not a task with a deliverable. **Drop or rewrite as a concrete goal.** |
  | *DNS monitoring and troubleshooting tools* | Already annotated *"covered in the new guide"*, and `docs/networking/coredns.md` exists. **Effectively done — close it.** |
  | *Consider DNS caching optimizations* | CoreDNS caches by default. 5 nodes, 10 ingresses, no observed resolution latency problem. Micro-optimisation with no symptom driving it. **Drop unless something starts failing.** |

### Recurring, not planned

- **Renovate batch lands Saturday** (weekend schedule).
- Trivy RBAC and compliance alerts fire only on a 24h **increase**
  (`ClusterRoleRBACIssuesIncreased`, `ClusterComplianceFailuresIncreased`,
  both warning, 2026-11-15). The standing counts (48 Critical RBAC, CIS 16,
  NSA 7, PSS 3+3) are inherent posture and are read in Grafana, not mailed.

---

## 🎯 **High Priority**

### 1. **Blackbox Exporter** ✅ Complete
- [x] **Blackbox Exporter** - Fully operational (deployed 2025-12-27, verified 2025-12-28)
- [x] Deploy blackbox exporter for endpoint monitoring (v0.25.0, 2 replicas)
- [x] Monitor external services availability (DNS, HTTP/HTTPS probes configured)
- [x] SSL certificate expiry monitoring for k8s.n37.ca domain (https_cert_expiry module)
- [x] Network latency and response time tracking (ICMP ping monitoring)
- [x] Add alerts for service downtime (12 PrometheusRule alerts configured)
- [x] Monitor Synology NAS web interface availability (10.0.1.204 monitored)

### 2. **Enhanced Alerting** ✅ Complete
- [x] **AlertManager SMTP Email** - Configured Gmail SMTP for critical alerts (2025-12-27)
- [x] **Alert Routing** - Critical → email, warning/info → null (reduce noise)
- [x] **Velero Backup Alerts** - 7 PrometheusRule alerts for backup monitoring
- [x] **HTML Email Templates** - Custom-formatted critical alert emails
- [~] ~~Configure AlertManager webhook to Discord/Slack/Telegram~~ - Not used (email preferred)
- [x] Implement tiered alerting (warning → suppress, critical → email)
- [x] **Predictive Disk Space Alerts** - Node filesystem, PVC, and Synology volume alerts with predict_linear() (2026-01-12)
- [x] **NAS Health Alerts** - Disk failures, RAID degradation, temperature, bad sectors, power status (2026-01-12)
- [x] **Alert runbooks** - Documented in secrets/SEALED-SECRETS.md and k8s-docs-n37 (2026-01-14)
- [x] **Test alert routing** - Verified email delivery (121 sent, 0 failed) (2026-01-14)

### 3. **Backup Strategy** ✅ Complete
- [x] **Velero** - Deployed for Kubernetes cluster backup (2025-12-27)
- [x] **CSI Snapshots** - Configured Velero to use CSI snapshots exclusively (2026-01-05)
- [x] **snapshot-controller** - Deployed v6.3.1 for VolumeSnapshot processing (2026-01-05)
- [x] Backup critical PVCs (Prometheus 50Gi, Grafana 5Gi, Loki 20Gi)
- [x] Daily PVC backups (2 AM, 30-day retention) - CSI snapshots operational
- [x] Weekly cluster resource backups (3 AM Sunday, 90-day retention)
- [x] Velero backup monitoring alerts (7 PrometheusRule alerts)
- [x] **Fixed VolumeSnapshot failures** - Upgraded snapshot-controller to v8.2.1, csi-snapshotter to v8.4.0 (2026-01-11)
- [x] **LocalStack Sync Wave Fix** - LocalStack at wave -7, before Velero (-5) ✓
- [x] **Schedule regular backup testing** - Velero B2 restore tested and validated (2026-01-14)
- [x] **Migrate from LocalStack to Backblaze B2** - Production backup storage (2026-01-14, PR #239)
- [x] **Test disaster recovery scenarios** - Namespace restore with SealedSecrets validated (2026-01-14)
- [x] **ArgoCD configuration backup automation** - Daily backup schedule at 1:30 AM (2026-01-14)

**Note:** Kopia file-level backups disabled in favor of CSI snapshots (more efficient for block storage)

---

## 🔍 **Monitoring & Observability Enhancements**

### 4. **Custom Dashboards** ✅ Complete
- [x] **Custom Grafana Dashboards** - 4 dashboards deployed via ConfigMap provisioning (2025-12-28)
- [x] Pi cluster temperature monitoring dashboard (per-node CPU temps with Raspberry Pi 5 specifics)
- [x] Node resource utilization dashboard (CPU, memory, disk per node)
- [x] Loki log volume and ingestion rate dashboard (log analytics and error tracking)
- [x] Create unified "cluster health" dashboard (Pi Cluster Overview with 12 panels)
- [x] **Migrate Uncommitted Dashboards to Code** - Completed audit, no migration needed (2025-12-28)
  - [x] Audit Grafana UI for any manually created or modified dashboards (30 total, all in ConfigMaps)
  - [x] Export uncommitted dashboards as JSON (N/A - no uncommitted dashboards found)
  - [x] Create ConfigMap manifests for exported dashboards (N/A - all 30 already in code)
  - [x] Add to kustomization and deploy via GitOps (N/A - all already deployed)
  - [x] Verify dashboards load correctly after migration (All 30 dashboards confirmed via sidecar)
  - [x] Document dashboard creation and modification workflow (Added comprehensive audit section)
- [x] Network utilization dashboard - Deployed initial cluster-wide network utilization view (2026-02-05)
- [x] Storage performance metrics (iSCSI latency, IOPS, throughput) - Dashboard deployed (PR #383, 2026-02-05)
- [x] Application performance monitoring (APM) dashboard - 8-row overview with service health, CPU/memory, blackbox endpoints, API server, network I/O, saturation (2026-02-13)

### 5. **Metrics Server Deployment** ✅ Complete
- [x] **Metrics Server** - Deployed for kubectl top and HPA (2025-12-28)
- [x] Deploy metrics-server for kubectl top commands
- [x] Enable Horizontal Pod Autoscaler (HPA) capabilities
- [x] Configure for resource-constrained Pi environment (50m CPU / 100Mi RAM)
- [x] Prometheus ServiceMonitor integration

### 6. **Log-Based Alerting** ✅ ENABLED (2026-03-01)
- [x] **Loki Ruler Alerting** - Enabled via structuredConfig (rulerConfig ignored when ruler.enabled=false)
- [x] Set up Loki alerting rules for error patterns (HighErrorLogRate, CriticalErrorLogs)
- [x] Alert on CrashLoopBackOff events (CrashLoopBackOffDetected)
- [x] Alert on OOMKilled events (OOMKilledDetected)
- [x] Alert on persistent pod failures (PersistentPodRestarts)
- [x] Create log-based SLO monitoring (Error rate tracking via HighErrorLogRate)
- [x] Additional alerts: HTTP 5xx errors, DB connection errors, auth failures, security events

**Status:** 9 LogQL rules in 4 groups deployed as ConfigMap with loki_rule label. k8s-sidecar loads rules to /rules/fake/ for embedded ruler in singleBinary mode. Alerts route to AlertManager (PR #489, 2026-03-01).

---

## 🛡️ **Security & Compliance**

### 7. **Security Scanning & Runtime Protection** ✅ Complete
- [x] **Trivy Operator** - Container vulnerability scanning (deployed 2026-01-05, chart 0.31.0)
  - [x] ServiceMonitor configured for Prometheus metrics
  - [x] VulnerabilityReports available via kubectl
  - [x] Scanning all cluster images automatically
  - [x] Node-collector tolerations for control-plane scanning (PR #345, 2026-01-30)
- [x] **Falco** - Runtime security monitoring (deployed 2026-01-29, chart 8.0.1)
  - [x] Modern eBPF driver for ARM64 efficiency
  - [x] DaemonSet running on all nodes including control-plane
  - [x] Falcosidekick with AlertManager and Loki integration
  - [x] Web UI at falco.k8s.n37.ca (PR #340)
  - [x] Custom rules for homelab (cryptocurrency mining, reverse shell detection)
  - [x] PrometheusRules for security alerts
  - [x] NetworkPolicy configured (PR #339, #344)
- [x] **OPA Gatekeeper** - Policy enforcement and admission control (deployed 2026-02-06, chart 3.21.1)
  - [x] 5 ConstraintTemplates: resource limits, allowed repos, required labels, block NodePort, container limits
  - [x] All constraints switched to deny mode (0 violations, 2026-02-07)
  - [x] Pi-optimized: 1 replica, 100m/256Mi requests, 500m/512Mi limits
  - [x] Prometheus metrics with ServiceMonitor
  - [x] NetworkPolicy configured
  - [x] System namespaces exempted (kube-system, argocd, gatekeeper-system)
- [x] Security policy definitions for workloads
- [x] Compliance reporting and alerting (PSS Baseline + Restricted alerts, weekly CronJob summary to AlertManager)
- [x] Create Grafana dashboard for vulnerability trends (completed 2026-02-08, PRs #410-412: fixed NetworkPolicy HBONE, Gatekeeper exemption, SBOM bug)

### 8. **Secrets Management** ✅ Complete
- [x] **Evaluation Complete** - Sealed Secrets recommended for homelab (2026-01-13)
  - Sealed Secrets: 1 pod, 9Mi RAM, simple, GitOps-native
  - External Secrets: 3 pods, 69Mi RAM, complex, requires backend
- [x] **Sealed Secrets Deployed** - bitnami-labs/sealed-secrets v2.16.2 (2026-01-13)
- [x] **Secrets Migrated to SealedSecrets** (2026-01-14)
  - unipoller-secret, external-dns (cloudflare + unifi), alertmanager-smtp-credentials
  - snmp-exporter-credentials, cert-manager cloudflare token, synology-csi client-info
  - (7 secrets total; pihole-web-password removed when Pi-hole was decommissioned Feb 2026)
- [x] **External Secrets Operator Removed** - Evaluation complete, not needed (2026-01-14)
- [x] **Secrets Directory Cleaned** - Only bootstrap secret (ArgoCD SSH key) remains (2026-01-14)
- [x] **Documentation Updated** - CLAUDE_NOTES.md and secrets/README.md updated
- [x] Set up SealedSecrets sealing key rotation automation - SealedSecrets controller key rotation enabled (30d, 2026-02-05); cert-manager separately handles TLS cert renewal automatically
- [x] Create runbook for adding new SealedSecrets (added to SEALED-SECRETS.md, PR #489, 2026-03-01)

### 9. **Network Policies** ✅ Complete (2026-01-25)
- [x] Define NetworkPolicies for namespace isolation (18 namespaces)
- [x] Implement ingress/egress rules for sensitive workloads
  - [x] localstack: Allow velero, ingress-nginx, prometheus; egress DNS only
  - [x] unipoller: Allow prometheus; egress DNS + UniFi controller
  - [x] loki: Allow alloy, prometheus, grafana; egress DNS + alertmanager + K8s API
  - [x] trivy-system: Allow prometheus; egress DNS + K8s API + registries
  - [x] velero: Allow prometheus; egress DNS + localstack + B2 + K8s API
  - [x] argo-workflows: Allow ingress-nginx, prometheus; egress DNS + K8s API + B2 (2026-01-24)
  - [x] cert-manager: Allow webhook validation, prometheus; egress DNS + K8s API + Let's Encrypt + Cloudflare (2026-01-25)
  - [x] external-dns: Allow prometheus, internal webhook; egress DNS + K8s API + Cloudflare + UniFi (2026-01-25)
  - [x] metallb-system: Allow prometheus, memberlist, webhook; egress DNS + K8s API (2026-01-25)
  - [x] ingress-nginx: Allow external traffic, prometheus; egress DNS + K8s API
  - [x] istio-system: Allow prometheus, webhook; egress DNS + K8s API + HBONE port 15008
  - [x] gatekeeper-system: Allow prometheus, webhook; egress DNS + K8s API
  - [x] falco: Allow prometheus, alertmanager, loki; egress DNS + K8s API
  - [x] default: Allow ingress-nginx, prometheus; egress DNS + K8s API
  - [x] argocd: Allow ingress-nginx, prometheus; egress DNS + K8s API + GitHub
  - [x] synology-csi: Allow K8s API; egress DNS + NAS iSCSI
  - [x] kube-system: Allow prometheus; egress DNS + K8s API (metrics-server port 10250)
  - [x] tigera-operator: Allow prometheus; egress DNS + K8s API
- [x] Test policy enforcement (all tests passed)
- [x] Document network segmentation strategy in k8s-docs-n37 (PR #60, 2026-01-29)

**Configuration:** See `manifests/base/network-policies/` for all policy definitions.

---

## 🚀 **Platform Enhancements**

### 10. **Service Mesh** ✅ DEPLOYED (2026-01-28)
- [x] Research lightweight service mesh options for Pi cluster
- [x] Evaluate **Linkerd** (lightweight, Pi-friendly) - Considered but Istio Ambient selected
- [x] Evaluate **Istio** (full-featured but resource-intensive) - Istio Ambient mode chosen
- [x] Proof-of-concept deployment in test namespace
- [x] Performance impact analysis on Pi 5 cluster (~38m CPU, ~145Mi memory)
- [x] Document decision and implementation plan
- **Status:** Istio Ambient Mesh deployed with mTLS on 29 pods across 6 namespaces
- **Note:** All 25 ArgoCD apps Synced and Healthy (OutOfSync resolved 2026-02-05, PRs #379-381)

### 11. **Ingress Enhancements** ✅ Complete
- [x] Document current nginx-ingress configuration *(Updated network-info.md with all 5 Ingresses, rate limits, hardening config)*
- [x] Implement rate limiting for public endpoints *(Already configured: 50-100 RPS + 20 conn limits on all Ingresses)*
- [ ] ~~Add ModSecurity WAF rules~~ *Deferred: 256Mi memory limit insufficient for OWASP CRS (~512-768Mi needed); not justified for private 10.0.10.0/24 network*
- [ ] ~~Configure geo-blocking if needed~~ *N/A: All services on private network (MetalLB IP 10.0.10.10 is RFC 1918), no public ingress*
- [x] Monitor ingress performance and errors *(Created 7 PrometheusRule alerts + Grafana dashboard with 20 panels)*

---

## 🏗️ **Infrastructure & DevOps**

### 12. **GitOps Enhancements**
- [x] **Renovate** - Automated dependency updates for Helm charts (deployed 2026-01-23)
  - [x] GitHub App installed and configured
  - [x] ArgoCD Application manifest scanning (Helm charts)
  - [x] Docker image tag updates in Kubernetes manifests
  - [x] Grouped updates (ArgoCD, monitoring, networking, security, backup)
  - [x] Weekend schedule (Sat/Sun 6am-9pm) to minimize disruption
- [x] **Pre-commit hooks for Kubernetes manifest validation** (PR #702, 2026-06-02) — kubeconform per-file + kustomize-build with kubeconform on rendered output; git-crypt paths excluded from text-mutating hooks
- [x] **Automated CI validation pipeline** (PR #702, 2026-06-02) — `.github/workflows/validate.yml` runs the full pre-commit suite on every PR + push to main (installs kustomize v5.4.3 + kubeconform v0.6.7)
- [ ] Expand GitOps workflow documentation
- [ ] Consider multi-cluster ArgoCD setup for dev/staging

**Configuration:** See `renovate.json` in repository root.

### 13. **Development & CI/CD Tools - Argo Workflows** ✅ DEPLOYED (2026-01-24)

**Phase 1: Argo Workflows Deployment** ✅ Complete
- [x] Deploy Argo Workflows v3.7.8 (Helm chart 0.47.1)
- [x] Configure sync-wave: -8 (after LocalStack, before Velero)
- [x] Set up artifact repository (Backblaze B2) ✅ Fixed (PRs #287-289, 2026-01-24)
- [x] Configure resource limits for Pi cluster constraints:
  - Controller: 50m CPU / 128Mi RAM (request), 100m / 256Mi (limit)
  - Server: 25m CPU / 64Mi RAM (request), 50m / 128Mi (limit)
- [x] Enable Prometheus ServiceMonitor for workflow metrics
- [x] NetworkPolicy enabled ✅ Fixed K8s API egress (PR #291, 2026-01-24)
- [x] Ingress configured at https://workflows.k8s.n37.ca (PR #293, 2026-01-24)
- [x] Create Grafana dashboards for workflow monitoring (2026-01-29)
- [x] Set up AlertManager rules for workflow failures (2026-01-30, PR #354)

**Phase 2: Workflow Integration**
- [ ] ARM64 container image build workflows
- [ ] Automated testing pipelines for infrastructure changes
- [x] Monthly backup validation workflows (Velero restore tests) ✅ **Delivered 2026-09-08 (PR #912), though NOT as an Argo Workflow.** `velero-restore-validator` is a CronJob in the `velero` namespace: it restores the newest real nightly backup into a scratch namespace, mounts the volume and reads bytes off it. Verified passing and failing. A separate `velero-backup-validation` CronWorkflow already existed and is SYNTHETIC only — it round-trips a ConfigMap it creates itself and never touches a PVC, which is why it coexisted with a 135-day unbacked-up volume. Both now run monthly; the CronJob is the one that proves restorability.
- [ ] Security vulnerability scanning workflows (Trivy integration) — **note:** continuous scanning is already operational via trivy-operator (VulnerabilityReports, ExposedSecretReports, delta alerting reworked 2026-09-07). This item is specifically about driving it from an Argo Workflow. Decide whether that form is still wanted before building it.
- [ ] Infrastructure compliance scan workflows — **note:** 4 ClusterComplianceReports (CIS, NSA, PSS baseline/restricted) are already produced by trivy-operator. As above, this item is about the Argo Workflow form specifically.

**Phase 3: Advanced Features**
- [x] SSO integration via oauth2-proxy ✅ **Done.** The argo-workflows Ingress carries `nginx.ingress.kubernetes.io/auth-url` pointing at `oauth2-proxy.oauth2-proxy.svc.cluster.local` — verified on the live Ingress 2026-09-10.
- [ ] Workflow templates library
- [ ] Automated dependency updates (Renovate integration)
- [ ] Multi-cluster workflow support (if dev/staging clusters added)

**Dependencies & Considerations:**
- Requires: Synology CSI (wave -30) for PVC storage ✓
- Requires: kube-prometheus-stack (wave -15) for monitoring ✓
- Optional: LocalStack (wave 0 → -7) for S3 artifact storage
- Resource Impact: ~600m CPU, ~768Mi RAM total (acceptable for 20-core cluster)

**Alternative Tools Considered:**
- [ ] Evaluate **Tekton** (more complex, higher resource usage)
- [ ] Evaluate **Gitea** vs **GitLab** for self-hosted git
- [x] **Zot** - CNCF OCI registry with pull-through proxy + Trivy CVE scanning (PR #571, 2026-04-23). Harbor skipped — no ARM64 images for Pi 5 cluster.
- [ ] Build and deployment automation for ARM64 custom containers

---

## 🌐 **Network & Access Management**

### 14. **CoreDNS Customization**
- [x] **Document current CoreDNS configuration** (k8s-docs-n37 PR #86, 2026-06-02) — `docs/networking/coredns.md`: live Corefile, plugin-by-plugin reference, split-horizon DNS walkthrough, troubleshooting, Prometheus metrics
- [ ] Custom DNS records for internal services
- [ ] DNS-based service discovery patterns
- [ ] DNS monitoring and troubleshooting tools (covered in the new guide)
- [ ] Consider DNS caching optimizations

### 15. **VPN & Remote Access** ✅ Complete (2026-04-17)
- [x] Remote access to cluster — handled by UniFi gateway VPN server (WireGuard/L2TP built-in)
- [x] Full home network access (NAS 10.0.1.x, cluster 10.0.10.x, MetalLB 10.0.10.10) via UniFi
- [x] ~~Deploy Tailscale/WireGuard on cluster~~ — closed as redundant; UniFi VPN is a superset
- [x] **oauth2-proxy** — deployed 2026-04-23 (PR #576). GitHub OAuth, restricted to user `imcbeth`, cookie domain `.k8s.n37.ca`. Protects Uptime Kuma, Argo Workflows; add 3 annotations to any ingress to extend coverage.
- [x] Public site hosting — Cloudflare Tunnel deployed for `lifeonabike.ca` (PRs #664–#678, 2026-05-31). No port-forward needed; outbound-only tunnel from cluster to Cloudflare edge.

**Decision:** UniFi gateway VPN server provides full network access. Cluster-side VPN adds complexity for zero gain. Tailscale Kubernetes Operator remains an option if per-service sharing with others is needed in the future.

---

## 🔧 **Operational Improvements**

### 16. **Documentation Enhancements**
- [x] **Operational runbooks** (k8s-docs-n37 PR #91, 2026-06-03) — `docs/operations/runbooks.md`: ArgoCD stuck syncs, pod restarts, rollbacks, PVC Terminating, cert renewal, Falco WebUI silent, Renovate force-rebase
- [x] **Disaster recovery procedures** (k8s-docs-n37 PR #92, 2026-06-03) — `docs/operations/disaster-recovery.md`: single node failure, control plane failure + etcd restore, PVC recovery, full cluster rebuild, NAS failure. Includes RTO/RPO targets table.
- [x] **Capacity planning documentation with growth projections** (k8s-docs-n37 PR #94, 2026-06-03) — `docs/operations/capacity-planning.md`: current baseline (CPU 13-32%, mem requests 24-34%, mem limits up to 80% on node01), per-resource detail, "when to add hardware" threshold table, predict_linear forecasting recipe, quarterly review checklist
- [x] **Cluster-internal network topology diagrams** (k8s-docs-n37 PR #93, 2026-06-03) — `docs/networking/cluster-topology.md`: Mermaid sequence diagrams for external client → backend, pod-to-pod HBONE, MetalLB VIP hairpin, DNS/egress paths
- [x] **Performance baseline documentation** (k8s-docs-n37 PR #95, 2026-06-03) — `docs/operations/performance-baseline.md`: measured P99/P95/avg values for apiserver (49ms read / 462ms write), etcd (24ms), CoreDNS (36ms), ingress (5-9ms), SLO probes (5-38ms), node load1 (0.6-2.2), container restarts (\<1/day), storage I/O, Prometheus self-metrics, Velero, image pulls. Mermaid diagnostic flowchart + quarterly refresh checklist.
- [ ] Document on-call procedures and escalation paths
- [x] Create k8s-docs-n37 guides for: cert-manager, metallb, ingress-nginx, localstack (completed in earlier sessions)

### 17. **Testing & Validation**
- [x] Chaos engineering with **Chaos Mesh** 2.8.2 — 4 scheduled experiments: pod-kill, network-delay, CPU-stress, node-failure simulation (PR #563, 2026-04-21). Note: Litmus has no ARM64 images; Chaos Mesh is the CNCF alternative with official ARM64 support.
- [ ] Load testing framework for applications
- [x] Backup and restore testing automation (monthly Velero DR validation CronWorkflow, deployed 2026-03-25)
- [x] Network failure simulation and recovery testing (network-delay-loki experiment via Chaos Mesh, weekly)
- [ ] Performance regression testing
- [x] Test node drain and pod eviction scenarios (pod-failure-node04 experiment via Chaos Mesh, monthly)

### 17a. **Storage Resilience — PVC Read-Only Remount Detection**

Tracked here because the failure mode keeps recurring after cluster restarts: btrfs / ext4 occasionally remount iSCSI-backed PVCs read-only after session interruption (UDR factory reset 2026-04-19, planned cluster restart 2026-06-04 hit Loki + Falco-Redis simultaneously). Pods stay `2/2 Running` because liveness probes don't exercise the write path, so the breakage is invisible until someone notices.

PR #728 (2026-06-04) adds **detection** for Loki specifically via `AlloyLokiPipelineDown` (catches the symptom in ~10 min from the upstream-side). The follow-ups below address **prevention** (catch it inside the pod's own probes) and **broader detection** (one mechanism that works across all stateful workloads, not just Loki).

- [~] **(Primary automation) Write-capability livenessProbe for stateful workloads** — survey 2026-06-04 results:

  | App | Status | Why |
  |---|---|---|
  | Uptime Kuma | ✅ Done (PR #731) | Shell available + chart exposes `livenessProbe` block |
  | LocalStack | ✅ Done (PR #732) | Shell available + plain manifests (no chart) |
  | Falco-Redis | ⏭️ Defer to controller | Shell available BUT falcosidekick chart hardcodes `tcpSocket` probe; no values override |
  | Loki | ⏭️ Defer to controller | Distroless container — no shell for `exec` probe |
  | Tempo | ⏭️ Defer to controller | Distroless container |
  | Zot | ⏭️ Defer to controller | Distroless container |

  Net result: 2 of 6 apps covered by per-app probes. The other 4 need the controller approach below.

- [x] **(Observability complement) Cluster-wide PVC writability monitor** ✅ **Done 2026-09-10 (PRs #940-943).** `pvc-writability-prober` Deployment in `synology-csi` execs into each workload's own pod and does touch+rm at its mount, exporting `pvc_writable{namespace,claim,pod,mountpath}`. Exec-based rather than a host-mounted DaemonSet, chosen deliberately: the alternative meant root + RW hostPath on `/var/lib/kubelet` across all 5 nodes. **Known limit: 3 of 8 PVCs (grafana, loki, zot) are distroless with no shell and cannot be probed this way** — reported as `pvc_writability_unprobeable`, not as failures. Alerts: `PVCNotWritable` (critical), `PVCWritabilityProberStale` (warning), `PVCWritabilityUnprobeable` (info).

- [ ] **(Backstop controller) Auto-remount controller** — once the writability metric exists, deploy a small controller that watches `pvc_writable == 0` and triggers `kubectl delete pod` on the affected workload. Catches cases where the livenessProbe approach doesn't fit (custom workloads, third-party charts whose probe spec isn't easily extended, broken probes themselves). **Default = automate.** Project policy: build the bot rather than leaving the runbook to humans, even at homelab scale. **UPDATE 2026-09-10:** the `pvc_writable` metric this depends on now exists (PRs #940-943), so this is unblocked — with one caveat worth weighing first: the prober cannot see grafana, loki or zot (distroless, no shell), so a backstop driven off `pvc_writable == 0` would silently not cover them. Those three are exactly the kind of third-party chart the backstop was meant to catch.

### 18. **Resource Optimization**
- [x] Audit resource requests/limits across all workloads (7 workloads adjusted, 2026-02-11)
- [x] Identify over-provisioned pods (resource right-sizing audit complete, net +928Mi requests)
- [x] Implement Vertical Pod Autoscaler (VPA) — fairwinds/vpa v4.11.0, recommender only, 7 VPA objects in Off mode (PR #522, 2026-03-25)
- [x] **Object-count ResourceQuotas for 14 stable namespaces** (PR #703, 2026-06-02) — count/pods, count/persistentvolumeclaims, count/services, count/configmaps, count/secrets. Object counts only (no CPU/memory quotas yet — too easy to mis-size). Excludes dynamic-workload + system namespaces.
- [x] **Storage capacity planning and alerting** — covered by `manifests/base/kube-prometheus-stack/storage-alerts.yaml`: NodeFilesystemSpaceLow/Critical/Predicted (predict_linear over 4h), NodeFilesystemInodesLow, PersistentVolumeSpaceLow/Critical/Predicted, plus Synology SNMP alerts (disk/RAID/volume/system temperature, bad sectors, power)
- [x] **Network bandwidth monitoring and alerting** (PR #710, 2026-06-03) — `network-alerts.yaml`: NodeNetworkReceiveErrors / NodeNetworkTransmitErrors, NodeNetworkReceiveDrops, NodeNetwork{Receive,Transmit}Saturation (>85% gigabit), NodeNetworkInterfaceDown, NodeConntrackTableNearFull/Full. Dashboard already deployed (network-utilization-dashboard.yaml, PR ~#383)

---

## 🌟 **Nice to Have**

### 19. **Pi Cluster Specific Monitoring**
- [x] **Power consumption tracking** (PR #726, 2026-06-04) — PoE per-port wattage already exposed via `unpoller_device_port_poe_watts`; per-node aligns to per-port. UPS integration deferred (no UPS deployed).
- [x] **PoE power draw per node** (PR #726, 2026-06-04) — alert `PiNodePoEPortHighDraw` fires on >15W sustained 15m; dashboard could follow if needed (data exists).
- [x] **NVMe thermal throttling detection** (PR #726, 2026-06-04) — `node_hwmon_temp_celsius{chip="nvme_nvme0"}` already exposed; alerts `PiNodeNVMeTempHigh` (>65°C 15m warning) + `PiNodeNVMeTempCritical` (>72°C 5m critical, past typical 70°C throttle).
- [x] **Track undervoltage events** (PR #726, 2026-06-04) — `node_hwmon_in_lcrit_alarm_volts` on `soc:firmware_raspberrypi_hwmon`; alert `PiNodeUndervoltage` fires immediately at 2m for lcrit_alarm > 0 (silent corruption risk if ignored).
- [ ] ARM64-specific performance optimizations — workload-level tuning concern, not monitoring; address as bottlenecks surface

### 20. **Application Deployments**
- [ ] Home Assistant integration
- [x] Private container registry — Zot v2.1.16 at registry.k8s.n37.ca (PR #571, 2026-04-23)
- [ ] Internal wiki or knowledge base
- [ ] Status page (Uptime Kuma or similar)
- [ ] Internal chat/collaboration tool

### 21. **Observability Maturity Enhancements**
- [x] **Distributed Tracing** — Tempo deployed 2026-04-23 (PR #574); OTLP via Alloy, trace↔logs (Loki) + trace↔metrics correlation in Grafana
- [~] **Continuous Profiling** — deferred 2026-06-04. Pyroscope singleBinary deployment is feasible (chart 2.0.3, ARM64 images verified) but adds non-trivial complexity: ~1Gi RAM, 10Gi PVC, Alloy scrape config, Grafana datasource, NetworkPolicy + ingress + cert. **Value at current scale is low** — most workloads are Helm-chart deployments not actively being optimized; the existing tracing + metrics stack covers the perf-investigation use cases we encounter. Revisit when a real production-perf problem can't be diagnosed with metrics + traces alone.
- [x] **Service Level Objectives (SLOs)** (PRs #704, #705, #707, #708, 2026-06-02) — multi-window multi-burn-rate alerts (Google SRE Workbook pattern) on 5 critical services. 99.5%/30d target. Fast burn (14.4x, 1h+5m), slow burn (6x, 6h+30m), budget-exhausted alerts. Two probe jobs: `blackbox-availability` (HTTPS via ingress, argocd + grafana) and `blackbox-availability-internal` (HTTP via ClusterIP, workflows + registry + lifeonabike). All 5 probes green.
- [x] **Error Budget Tracking** (PR #704, 2026-06-02) — `slo:error_budget_consumed:ratio_30d` recording rule (0-1 clamped). Future: Grafana dashboard.
- [~] **Anomaly Detection** — deferred 2026-06-04. ML-based anomaly detection is overkill at homelab scale: existing infrastructure (~70 PrometheusRule alerts across 8 rule files, SLO burn-rate alerts, predict_linear forecasting for storage/network) already covers the practical detection use cases. ML would add an entire pipeline (training data, model lifecycle, label noise) for marginal lift over threshold alerts that are tuned to actual cluster patterns. Revisit if alert fatigue becomes a problem or if a complex regression keeps slipping past the current rules.
- [x] **Synthetic Monitoring** — covered by Uptime Kuma (PR #573, status.k8s.n37.ca, 15 monitors across 3 groups via internal ClusterIP DNS) + blackbox SLO probes. True user-journey testing (form fills, multi-step) deferred until needed.

### 22. **Disaster Recovery Testing**
- [x] **Monthly DR Drills** - Automated DR validation CronWorkflow (1st of month 6am MT), 8-step backup/restore cycle, validated 2026-03-25 in 3m45s (PR #522-524)
- [x] **Velero Restore Testing** - Monthly Argo Workflows CronWorkflow: check-bsl → create-backup → verify-backup → test-restore → verify-restore → cleanup. ✅ 9/9 steps green.
- [x] **Chaos Engineering** — Chaos Mesh 2.8.2 deployed (PR #563, 2026-04-21). Litmus has no ARM64 images. 4 scheduled experiments: pod-kill, network-delay, CPU-stress, node-failure simulation.
- [x] **Network Partition Testing** — Chaos Mesh `network-delay-loki` experiment running weekly (validates monitoring stack resilience to network jitter)
- [x] **Node Failure Scenarios** — Chaos Mesh `pod-failure-node04` experiment monthly + ad-hoc node drain validated during cluster maintenance
- [ ] **Control Plane Failure** — Test etcd backup/restore procedures (single control-plane node; manual procedure documented in k8s-docs-n37 disaster-recovery guide)

### 23. **Cost Optimization & Efficiency**
- [ ] **Resource Right-Sizing** - Analyze actual vs requested resources
- [ ] **Spot/Preemptible Instances** - Not applicable for bare metal, document for future cloud consideration
- [ ] **Storage Optimization** - Compress old logs, optimize retention policies
- [ ] **Network Egress Optimization** - Monitor and optimize outbound traffic
- [ ] **Power Consumption Tracking** - PoE monitoring and efficiency analysis
- [ ] **Carbon Footprint** - Calculate and optimize cluster carbon footprint

### 24. **LLM Hosting & AI Infrastructure** (Planning)
- [ ] **GPU Hardware** - Add GPU-capable unit to cluster (planned)
- [ ] **Evaluate inference frameworks** - vLLM, Ollama, LocalAI, llama.cpp for ARM64/GPU
- [ ] **Kubernetes GPU scheduling** - NVIDIA device plugin or equivalent
- [ ] **Model storage** - Plan NFS/iSCSI storage for large model weights (7B-70B+ parameter models)
- [ ] **Resource isolation** - Dedicated node pool or taints/tolerations for GPU workloads
- [ ] **API gateway** - OpenAI-compatible API endpoint for model serving
- [ ] **Monitoring** - GPU utilization, inference latency, token throughput dashboards
- [ ] **Model management** - Version control and deployment pipeline for models
- [ ] **Network considerations** - High-bandwidth model loading, inference API exposure

---

## 📅 **Implementation Priorities**

Items are organized by priority, not by timeline. Focus on:

### **Phase 1: Foundation & Reliability** ✅ Complete
1. ✅ Backup strategy (Velero + critical PVC backups)
2. ✅ Enhanced alerting (AlertManager notifications)
3. ✅ Metrics server deployment
4. ✅ Blackbox exporter for endpoint monitoring

### **Phase 2: Security & Observability** ✅ Complete
1. ✅ Security scanning (Trivy Operator)
2. ✅ Secrets management migration (SealedSecrets)
3. ✅ Blackbox exporter for endpoint monitoring
4. ✅ Custom Grafana dashboards

### **Phase 3: Advanced Features** ✅ Complete
1. ✅ GitOps enhancements (Renovate deployed 2026-01-23)
2. ✅ Network policies implementation (18 namespaces isolated)
3. ✅ Development tools and CI/CD (Argo Workflows deployed 2026-01-24)
4. ✅ Service mesh (Istio Ambient deployed 2026-01-28)

### **Phase 4: Optimization & Expansion** (In Progress)
1. ✅ Resource optimization and VPA (deployed 2026-03-25)
2. ✅ Monthly DR validation workflow (deployed 2026-03-25)
3. ✅ Chaos engineering with Chaos Mesh 2.8.2 (PR #563, 2026-04-21)
4. Advanced networking and VPN (Tailscale/WireGuard)
5. Additional application deployments — ✅ Zot registry (PR #571, 2026-04-23), Home Assistant (pending)

---

## 🔄 **ArgoCD Sync Wave Optimization**

### Current Sync Wave Order (Updated 2026-04-17)

```
Wave -100: tigera-operator (CNI foundation - ArgoCD-managed)
Wave  -50: argocd (self-management)
Wave  -40: network-policies (namespace isolation)
Wave  -35: metallb (networking foundation)
Wave  -30: synology-csi (storage driver)
Wave  -25: sealed-secrets (secrets management)
Wave  -20: unipoller (UniFi metrics collection)
Wave  -15: kube-prometheus-stack (monitoring stack)
Wave  -12: loki (log aggregation)
Wave  -11: alloy (log collection, replaced Promtail 2026-03-01)
Wave  -10: cert-manager, external-dns, metrics-server (certificates & DNS & metrics)
Wave   -8: argo-workflows (CI/CD)
Wave   -7: localstack (S3 mock for Velero)
Wave   -6: gatekeeper (admission control + ConstraintTemplates)
Wave   -5: gatekeeper-policies, velero, falco (Constraints, backup, runtime security)
Wave   -4: vpa (Vertical Pod Autoscaler)
```

### ✅ Resolved Issues

**1. LocalStack Dependency Conflict** ✅ FIXED
- **Problem**: Velero (wave -5) depended on LocalStack (wave 0)
- **Solution**: LocalStack moved to wave -7, now deploys before Velero
- **Status**: Resolved - Velero BackupStorageLocation is available on startup

**2. UniFi Poller Timing**
- **Current**: Wave -20 (before monitoring stack)
- **Analysis**: Could move to -10 or -5 (no critical dependencies)
- **Decision**: Keep at -20 (metrics available when Prometheus starts)

### Validated Dependencies

- **Tigera Operator** (-100) → CNI available before all other workloads
- **ArgoCD** (-50) → Deploys itself after CNI is ready
- **MetalLB** (-35) → Provides LoadBalancer IPs before services need them
- **Synology CSI** (-30) → Storage driver available before PVCs
- **kube-prometheus-stack** (-15) → Uses CSI for 50Gi Prometheus PVC
- **Loki** (-12) → Uses CSI for 20Gi log storage PVC
- **Alloy** (-11) → Log collector DaemonSet, depends on Loki being available
- **cert-manager** (-10) → Independent, issues certs on-demand
- **external-dns** (-10) → Works with TLS Ingresses (safe timing)
- **LocalStack** (-7) → S3 mock available before Velero
- **Gatekeeper** (-6) → Admission control after monitoring, before app workloads
- **Velero** (-5) → Uses CSI and LocalStack S3
- **Falco** (-5) → Runtime security after monitoring is ready

### 🎯 Recommended Actions

1. **Optional Optimizations**:
   - Move UniFi Poller to -10 (aligns with other non-critical monitoring)

### 📊 Sync Wave Best Practices

**Critical Infrastructure** (Wave -50 to -30):
- Self-managed components (ArgoCD)
- Networking foundation (MetalLB, CNI)
- Storage drivers (Synology CSI)

**Monitoring & Logging** (Wave -20 to -10):
- Metrics collection (UniFi Poller)
- Monitoring stack (Prometheus, Grafana, AlertManager)
- Log aggregation (Loki, Alloy)
- Certificates and DNS (cert-manager, external-dns)

**Operational Tools** (Wave -10 to 0):
- CI/CD (Argo Workflows)
- Testing infrastructure (LocalStack)
- Backup solutions (Velero)

**Applications** (Wave 0+):
- User-facing services
- Development tools
- Internal applications

---

## 🔁 **Active Follow-Ups** (opened 2026-09-07)

Tracking list for work identified during the 2026-09-06/07 sessions. Update the
status column as items land; do not delete completed rows — the history is the
point.

| # | Item | Status | Notes |
|---|---|---|---|
| F1 | **Velero delayed-alert cried wolf on the weekly schedule** | ✅ Done 2026-09-07 | PR #889. Flat 24h threshold applied to a weekly cron fired ~6 days out of 7. Split into `VeleroBackupDelayed` (daily, 24h) + `VeleroWeeklyBackupDelayed` (weekly, 8d). |
| F2 | **Trivy CVE alert backlog — 51 permanent alerts** | ✅ Done 2026-09-07 | PR #890. `> 0` per-workload replaced with `CriticalVulnerabilitiesIncreased` (24h delta) + `ImageCriticalVulnerabilitiesHigh` (per-image > 10). 51 → 5 + a regression signal. |
| F3 | **Stale VulnerabilityReports for dead ReplicaSets** | ✅ Closed 2026-09-07 — **no fix warranted** | Measured rather than assumed, and **my original framing was overstated**. Only **12 of 111** reports point at dead ReplicaSets, and the alerting harm is self-correcting: the stale `argocd:v3.4.5`/`v3.5.0` entries had already aged out unaided, and all 4 images currently matching `ImageCriticalVulnerabilitiesHigh` are verified running. Residual cost is 311 dead ReplicaSet objects (median age 138d) — modest etcd usage, and lowering `revisionHistoryLimit` across many Helm-managed charts is disproportionate to that. Revisit only if etcd size becomes a concern. |
| F4 | **`ignoreDeps` audit for wrong dep names** | ✅ Done 2026-09-07 — **all correct** | Verified against the depNames Renovate actually uses, read from its own PR titles: `registry.k8s.io/ingress-nginx/kube-webhook-certgen` (#517), `golift/unifi-poller` (#558), `velero/velero-plugin-for-aws` (#813) — all three match their `ignoreDeps` entries exactly, and no PR has been opened for any of them since its ignore was added. The synology failure was specifically a **bare name vs full image path** (`synology-csi` vs `synology/synology-csi`); none of the remaining entries has that shape. |
| F5 | **Flink UI uptime-kuma monitor points at a dead demo** | ✅ Closed 2026-09-08 | Resolved by you deleting the monitor in the Uptime Kuma UI. It could not be fixed via GitOps — 1.x monitors live only in SQLite with no API. Diagnosis stands: the monitor watched a batch demo (`kafka-to-s3` FAILED, `file-to-kafka` FINISHED, 0 pods) whose Service exists only while a job runs, so `DOWN` was the correct reading. Cleared the last `UptimeKumaMonitorDown`. Lesson recorded in docs: monitor services, use workflow alerting for batch. |
| F6 | **UNVR uptime-kuma monitor down** | ✅ Resolved 2026-09-07 | Now **UP**. The monitor URL is `https://10.0.20.131` — the device moved from `.130`, so the earlier failure was a stale IP rather than a dead device. No action needed. 14 of 15 monitors green. |
| F7 + F13 | **Dead-man switch for pvc-ro-remediator** | ✅ Done 2026-09-07 | PR #904. `remediator-deadman` CronJob in `default`, every 6h. Reads the remediator's Job history via the K8s API and emails directly through curl's `smtps`, reusing AlertManager's credentials. **No volumes, no Prometheus, no AlertManager** — that was the whole difficulty, since Prometheus/Uptime-Kuma/Grafana/Loki all sit on iSCSI PVCs and so share the exact failure mode being watched. Bounds "silently dead" to 6h instead of 16 days. All three paths tested live: healthy (silent), failure (detected), and a real SMTP send (delivered). |
| F8 | **uptime-kuma image pinned to the 1.x line** | ✅ Closed 2026-09-07 (PR #908, #909) | Migrated `1.23.17-debian` → `2.5.3`. Completed in ~58 min, 0 restarts, 14 monitors intact. Two hazards found in pre-flight: 2.x **drops the `-debian` suffix** (`2.5.3-debian` does not exist), and the liveness probe (180s + 3×30s) would have killed the container ~270s into the migration, mid-write — raised to 900s for the run, reverted after. History preserved as aggregates (`stat_daily` back to 2026-06-02); raw heartbeats fell 1,950,590 → 31,957 by design. Rollback artifacts kept: `pre2x.db` on the PVC + off-cluster gzip. |
| F9 | **CPUThrottlingHigh — 7 permanent alerts** | ✅ Done 2026-09-07 | PRs #894 + #895. Measured first: containers throttled 51-78% while using **3-15%** of their CPU limits. Raised burst ceilings (#894) — real win, node-exporter scrape **801ms → 205ms** — but throttling only fell 51%→29% because the burst is *instantaneous* (CFS accounts per 100ms period; clearing 25% would need ~1000m on a process averaging 14m). So the rule was the problem: disabled upstream `CPUThrottlingHigh`, added `CPUThrottlingHighSaturated` requiring throttling >25% **AND** utilization >50% (#895). Validated: 0 matches, correct — most-utilized container is tempo at 34.7%. |
| **F11** | **Six PrometheusRules had never loaded** | ✅ Done 2026-09-07 | PR #896. Found while verifying F9's replacement rule reached Prometheus — it hadn't, and nor had five others. Missing `release: kube-prometheus-stack`, so `ruleSelector` never matched: `blackbox-exporter`, `log-pipeline`, `network`, `pi-cluster`, `slo`, `storage`. **Undervoltage detection and the entire SLO burn-rate framework had never evaluated.** Third instance of this bug (velero-alerts, 198 days, PR #848). Rule groups went 55 → 70. |
| **F12** | **CI check: every PrometheusRule carries the release label** | ✅ Done 2026-09-07 | PR #898. `scripts/validate-prometheusrules.sh` wired as a pre-commit hook; scans **by content, not filename**, so it finds rules embedded in multi-doc manifests. Verified both directions. **It immediately caught a seventh dormant rule** the F11 audit had missed: `pvc-mount-monitor-alerts` (inside `pvc-mount-monitor.yaml`, not an `*alerts*.yaml` file) — `PVCMountReadOnly` had never loaded. Rule groups 55 → 71. |
| **F14** | **Audit the rules resurrected by F11/F12** | ✅ Done 2026-09-07 | PRs #900 + #902. Audited all 6 files three ways: (1) rule health per Prometheus — 0 errors; (2) every referenced metric exists and its **selector matches real series** — all do, incl. `PiNodeUndervoltage` (5 series, all 0) and the SLO framework (5 targets, 99.99% availability); (3) **threshold headroom vs current value** — which caught the one real problem. Net: 4 alerts fixed, rest verified sound. |
| F10 | **Cluster RBAC alerts** | ✅ Done 2026-09-07 | PR #892. Scope was larger than first catalogued: `HighRiskRBACPermissions` returned at **51x** once Trivy scans finished re-running post-reboot. It was the un-aggregated twin of `CriticalClusterRoleRBACIssues` — same metric, same condition, 52 alerts for one thing. Dropped the per-series rule. Findings are real but inherent (KSV041 manage-secrets 38x, KSV046 manage-all-resources 15x on operator ClusterRoles); surviving alert documented as a "did the count change" signal. |

| **F15** | **Uptime Kuma monitors are unmanaged state** | ✅ Closed 2026-09-10 (PR #935, #936) — as DETECTION | Monitor definitions live only in uptime-kuma's SQLite DB. Declarative management remains impossible: 2.5.3 has no monitor REST API (`/api/monitors` returns the SPA's HTML, identical to a made-up control endpoint), and its real interface is socket.io. Built a daily CronJob that diffs the live set against a committed baseline ConfigMap and fails on divergence, with `UptimeKumaMonitorDrift` carrying it to email. Verified both directions: clean run passes, injected drift is caught and named. **It cannot repair drift** — a human applies the change in the UI and refreshes the baseline via PR, which is deliberate: that diff is the audit trail these monitors otherwise lack. |

### Alert-noise scorecard

Progress on the noise problem, measured as total firing alerts:

| Point in time | Firing | Change |
|---|---|---|
| Start of triage (2026-09-07) | 66 | — |
| After F1 (Velero cadence split, PR #889) | 65 | −1 permanent false positive |
| After F2 (CVE alert redesign, PR #890) | 66* | 51 CVE alerts removed; 51 RBAC alerts surfaced as scans completed |
| After F10 (RBAC dedup, PR #892) | 21 | −51 duplicates |
| After F9 (#894 + #895) + F11 (#896) | 10 | −7 CPU throttling, +15 rule groups resurrected |
| After F12 (#898) | 10 | +1 rule group (PVCMountReadOnly finally loaded) |
| Resurrected rules began evaluating | 17 | +7 — **real findings, previously invisible** |
| After F14 first pass (#900) | 10 | −7: three threshold/scope bugs in never-validated rules |
| After F14 completion (#902) | **9** | Synology disk-temp split by device class; audit found no other defects |

\* the CVE fix landed as Trivy's post-reboot re-scan was still completing, so the RBAC alerts appeared in the same window. Net effect: **66 → 10**, and the survivors are either genuine (`CriticalVulnerabilitiesIncreased` correctly caught today's +13) or known-open items on this list.

### What the F14 audit method was

Worth reusing whenever rules come online that have never run. Three passes, cheapest first:

1. **Rule health** — `/api/v1/rules` reports `health` and `lastError` per rule. Catches syntax and evaluation errors. Result: 0 errors.
2. **Selector reality** — a rule can be healthy and still be dead if its metric has no series, or its label selector matches nothing. Checked every referenced metric exists *and* that the specific selector returns series. Result: all sound — `node_hwmon_in_lcrit_alarm_volts{chip="soc:firmware_raspberrypi_hwmon"}` returns 5 series (all 0, i.e. no undervoltage), and `probe_success{slo_target!=""}` returns 5.
3. **Threshold headroom** — compare each threshold against the metric's *current* value. This is what caught the real defect: NAS disk temp at 46°C against a 50°C threshold. Too tight to be a coincidence, and indeed the 46°C was the M.2 NVMe being measured against an HDD threshold.

Pass 3 is the one worth remembering. Passes 1 and 2 prove a rule *can* fire; only pass 3 tells you whether it will fire *at the right time*.

### Why this list exists

Three separate failures in one week traced to the same root cause: **a
monitoring control that exists but does not work is worse than none**, because
it stops anyone looking.

- Velero plugin pinned only by a code comment → Renovate bumped past it → 16 days of silent backup failure
- `velero-alerts` PrometheusRule missing its `release` label → never loaded in 198 days → the alert that would have caught the above
- `ignoreDeps: ["synology-csi"]` with the wrong dep name → silently ineffective

And two more traced to the sibling problem: **an alert nobody reads is the same
as no alert.** `TargetDown` fired correctly for 77 days on two blind scrape
targets; 51 permanent Trivy alerts and a mis-thresholded Velero alert were
actively burying it.

F2, F9 and F10 are all instances of the second problem. Working them down is
what keeps the alert stream trustworthy.

---

## 📋 **Notes**

- **Resource Constraints:** All implementations must consider the Pi 5 cluster constraints (80GB RAM total, 20 ARM cores)
- **Testing Strategy:** Test all implementations in a development namespace before production deployment
- **Documentation First:** Document all configurations and procedures for maintainability
- **GitOps Workflow:** All changes must go through PR workflow, never direct kubectl apply to production
- **Regular Reviews:** Review and update this TODO list monthly based on cluster evolution
- **Monitoring First:** Ensure monitoring is in place before deploying new workloads

---

## 🔗 **References**

- **CLAUDE_NOTES.md** - Detailed session notes and troubleshooting history
- **k8s-docs-n37/** - Comprehensive documentation site
- **Hardware.md** - Cluster hardware specifications
- **network-info.md** - Network configuration (to be expanded)
