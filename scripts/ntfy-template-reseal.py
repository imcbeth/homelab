#!/usr/bin/env python3
"""Replace the ntfy message template in the alertmanager-ntfy secret.

WHY THIS EXISTS
---------------
Alertmanager pushes to ntfy.sh through webhook_configs with ntfy's own
templating (`tpl=yes`). The whole URL, private topic included, lives in the
alertmanager-ntfy SealedSecret (url_critical, url_warning), and so does the
message template, as a query parameter.

That template rendered every alert's summary AND description. Our
descriptions are runbook notes (median 157 characters, up to 1,196), and
ntfy.sh refuses a message over 4,096 bytes once rendered. On 2026-12-17 a
group of five AlloyLokiWriteFailures (976 characters each) was refused with
HTTP 400 "message or title is too large after replacing template", and
Alertmanager does not retry a 4xx: that push never arrived.

The new template sends one line per alert, its summary (at most 112
characters across all 287 rules), plus a pointer to the email, which still
carries every description. Five alerts cannot overflow it.

WHAT IT CHANGES
---------------
Only the message parameter (`message`, `msg` or `m`) of each URL. The topic,
`tpl`, title, priority and tags are kept as they are.

The URLs are never printed. Reports show parameter names and lengths only,
and errors are reduced to an HTTP status so that no exception text can carry
a URL.

USAGE
-----
    scripts/ntfy-template-reseal.py               # dry run: what would change
    scripts/ntfy-template-reseal.py --test        # push a worst-case sample
                                                  # through the new warning URL
    scripts/ntfy-template-reseal.py --write       # re-seal the SealedSecret file
    scripts/ntfy-template-reseal.py --self-test   # no cluster needed
"""

import argparse
import base64
import json
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

NAMESPACE = "default"
SECRET = "alertmanager-ntfy"
KEYS = ("url_critical", "url_warning")
SEALED_FILE = "manifests/base/kube-prometheus-stack/alertmanager-ntfy-sealed.yaml"
MESSAGE_ALIASES = ("message", "msg", "m")

# Go template, rendered by ntfy against the Alertmanager webhook JSON.
# `or` falls back to the alert name for a rule without a summary, and a zero
# truncatedAlerts is falsy, so the "+N more" line only shows when Alertmanager
# cut the group at max_alerts.
TEMPLATE = (
    "{{range .alerts}}"
    "{{or .annotations.summary .labels.alertname}}"
    "{{if .labels.namespace}} ({{.labels.namespace}}){{end}}\n"
    "{{end}}"
    "{{if .truncatedAlerts}}+{{.truncatedAlerts}} more. {{end}}"
    "Details by email."
)

NTFY_LIMIT = 4096
MAX_ALERTS = 5           # webhook_configs max_alerts in kube-prometheus-stack values
LONGEST_SUMMARY = 112    # across all PrometheusRules, 2026-12-19
LONGEST_NAMESPACE = 63   # Kubernetes limit


def rewrite(url):
    """Return url with its message parameter replaced by TEMPLATE."""
    parts = urllib.parse.urlsplit(url)
    query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    kept = [(k, v) for k, v in query if k not in MESSAGE_ALIASES]
    if not any(k == "tpl" and v.lower() in ("yes", "true", "1") for k, v in kept):
        raise ValueError("URL has no tpl=yes; refusing to add a template it would not render")
    kept.append(("message", TEMPLATE))
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(kept)))


def describe(url):
    """Parameter names and lengths only: safe to print."""
    query = urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query, keep_blank_values=True)
    return ", ".join(f"{k}({len(v)})" for k, v in query)


def worst_case_render_length():
    line = LONGEST_SUMMARY + len(" ()") + LONGEST_NAMESPACE + 1
    return MAX_ALERTS * line + len("+999 more. Details by email.")


def read_secret():
    out = subprocess.run(
        ["kubectl", "get", "secret", SECRET, "-n", NAMESPACE, "-o", "json"],
        capture_output=True, text=True, check=False)
    if out.returncode:
        sys.exit(f"cannot read secret {NAMESPACE}/{SECRET} (kubectl exit {out.returncode})")
    data = json.loads(out.stdout)["data"]
    missing = [k for k in KEYS if k not in data]
    if missing:
        sys.exit(f"secret lacks keys: {missing}")
    return {k: base64.b64decode(data[k]).decode() for k in KEYS}


def sample_payload():
    alert = {
        "status": "firing",
        "labels": {"alertname": "NtfyTemplateTest", "severity": "warning",
                   "namespace": "x" * LONGEST_NAMESPACE},
        "annotations": {"summary": "ntfy template test: " + "s" * (LONGEST_SUMMARY - 20),
                        "description": "d" * 1200},
    }
    return {"version": "4", "status": "firing", "receiver": "email-warning",
            "groupLabels": {"alertname": "NtfyTemplateTest"},
            "commonLabels": {"alertname": "NtfyTemplateTest", "severity": "warning"},
            "commonAnnotations": {}, "truncatedAlerts": 2,
            "alerts": [alert] * MAX_ALERTS}


def send_test(url):
    body = json.dumps(sample_payload()).encode()
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, ""
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read()).get("error", "")
        except ValueError:
            detail = ""
        return e.code, detail
    except (urllib.error.URLError, OSError) as e:
        return 0, type(e).__name__


def seal(urls):
    cert = subprocess.run(
        ["kubectl", "get", "secret", "-n", "kube-system",
         "-l", "sealedsecrets.bitnami.com/sealed-secrets-key=active",
         "-o", "jsonpath={.items[0].data.tls\\.crt}"],
        capture_output=True, text=True, check=False)
    if cert.returncode or not cert.stdout:
        sys.exit("cannot read the active sealed-secrets certificate")
    secret = {"apiVersion": "v1", "kind": "Secret",
              "metadata": {"name": SECRET, "namespace": NAMESPACE},
              "type": "Opaque", "stringData": urls}
    # The certificate is public; only the plaintext Secret must stay off disk,
    # and it goes to kubeseal on stdin.
    with tempfile.NamedTemporaryFile(suffix=".pem") as certfile:
        certfile.write(base64.b64decode(cert.stdout))
        certfile.flush()
        out = subprocess.run(["kubeseal", "--cert", certfile.name, "--format", "yaml"],
                             input=json.dumps(secret), capture_output=True, text=True,
                             check=False)
    if out.returncode:
        sys.exit(f"kubeseal failed (exit {out.returncode})")
    with open(SEALED_FILE, "w", encoding="utf-8") as f:
        f.write(out.stdout if out.stdout.startswith("---") else "---\n" + out.stdout)


def self_test():
    base = "https://ntfy.sh/topic123?tpl=yes&t=%7B%7B.status%7D%7D&p=3&tags=warning"
    for alias in MESSAGE_ALIASES:
        new = rewrite(f"{base}&{alias}=old")
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(new).query)
        assert urllib.parse.urlsplit(new).path == "/topic123", "topic changed"
        assert q["message"] == [TEMPLATE], f"{alias}: template not set"
        assert not any(a in q for a in ("msg", "m")), f"{alias}: old alias kept"
        assert q["t"] == ["{{.status}}"] and q["p"] == ["3"] and q["tpl"] == ["yes"]
    try:
        rewrite("https://ntfy.sh/topic123?m=x")
        raise AssertionError("accepted a URL without tpl=yes")
    except ValueError:
        pass
    assert "topic123" not in describe(base), "describe() leaks the topic"
    assert worst_case_render_length() < NTFY_LIMIT // 4, worst_case_render_length()
    print(f"self-test OK (worst case ~{worst_case_render_length()} of {NTFY_LIMIT} bytes)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--test", action="store_true")
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        self_test()
        return

    current = read_secret()
    new = {k: rewrite(v) for k, v in current.items()}
    for k in KEYS:
        print(f"{k}:\n  now: {describe(current[k])}\n  new: {describe(new[k])}")
    print(f"worst-case rendered message: ~{worst_case_render_length()} of {NTFY_LIMIT} bytes")

    if args.test:
        status, detail = send_test(new["url_warning"])
        print(f"test push via new url_warning: HTTP {status} {detail}".rstrip())
        sys.exit(0 if 200 <= status < 300 else 1)
    if args.write:
        seal(new)
        print(f"sealed into {SEALED_FILE}")


if __name__ == "__main__":
    main()
