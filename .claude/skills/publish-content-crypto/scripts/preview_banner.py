#!/usr/bin/env python3
"""Render a share banner WITHOUT posting anything, so it can be looked at first.

Copies the Share workflow's nodes up to and including the APITemplate node into
a throwaway workflow, runs it, saves the PNG and deletes the copy. The live
Share workflow is only read, never edited. n8n must be running.

  preview_banner.py --type post --slug what-is-dac8 --out <dir>
"""
import argparse, json, os, time, urllib.error, urllib.request, uuid

BASE = "http://localhost:5678"  # not 127.0.0.1: n8n binds IPv6 localhost
KEY_FILE = os.path.expanduser("~/Coding/crypto-wiki-automation/.n8n-api-key")
SHARE = {"post": "LUkP4LjfcWefJZpJ", "exchange": "KYJga45bwixvg8DY", "og": "5dyD2hHUqfHCV8Rw"}


def api(method, path, body=None):
    req = urllib.request.Request(
        BASE + "/api/v1" + path, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"X-N8N-API-KEY": open(KEY_FILE).read().strip(), "Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read() or b"{}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path}: {e.code} {e.read().decode()[:300]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--type", choices=SHARE, required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    live = api("GET", f"/workflows/{SHARE[a.type]}")
    nodes = {n["name"]: n for n in live["nodes"]}
    trigger = next(n for n in live["nodes"] if "formTrigger" in n["type"])["name"]
    image = next(n for n in live["nodes"] if "apiTemplateIo" in n["type"])["name"]

    # Walk back from the image node; everything after it (upload, posts) is left out.
    keep, todo = {image}, [image]
    while todo:
        target = todo.pop()
        for src, conn in live["connections"].items():
            if any(c["node"] == target for out in conn.get("main", []) for c in out or []) and src not in keep:
                keep.add(src); todo.append(src)
    conns = {}
    for src in keep:
        outs = [[c for c in out or [] if c["node"] in keep] for out in live["connections"].get(src, {}).get("main", [])]
        if any(outs):
            conns[src] = {"main": outs}

    path = "banner-" + uuid.uuid4().hex
    hook = {"id": str(uuid.uuid4()), "name": "Hook", "type": "n8n-nodes-base.webhook", "typeVersion": 2,
            "position": [0, 0], "webhookId": path,
            "parameters": {"path": path, "httpMethod": "GET", "responseMode": "onReceived", "options": {}}}
    # Stands in for the form trigger under the same name, so expressions still resolve.
    start = {"id": str(uuid.uuid4()), "name": trigger, "type": "n8n-nodes-base.code", "typeVersion": 2,
             "position": [200, 0], "parameters": {"jsCode": f"return [{{json: {{slug: {json.dumps(a.slug)}}}}}];"}}
    conns["Hook"] = {"main": [[{"node": trigger, "type": "main", "index": 0}]]}
    tmp = api("POST", "/workflows", {"name": "TMP banner preview", "settings": {"executionOrder": "v1"},
              "nodes": [hook, start] + [nodes[n] for n in keep if n != trigger], "connections": conns})["id"]
    try:
        api("POST", f"/workflows/{tmp}/activate")
        time.sleep(1)
        urllib.request.urlopen(f"{BASE}/webhook/{path}", timeout=30).read()
        ex, deadline = None, time.time() + 50
        while time.time() < deadline:
            time.sleep(2)
            d = api("GET", f"/executions?workflowId={tmp}&limit=1&includeData=true")["data"]
            if d and d[0]["status"] in ("success", "error", "crashed"):
                ex = d[0]; break
    finally:
        api("POST", f"/workflows/{tmp}/deactivate")
        api("DELETE", f"/workflows/{tmp}")
    if not ex or ex["status"] != "success":
        err = ((ex or {}).get("data", {}).get("resultData", {}).get("error") or {}).get("message", "timed out")
        raise SystemExit(f"banner preview failed: {err}")

    url = ex["data"]["resultData"]["runData"][image][-1]["data"]["main"][0][0]["json"]["download_url_png"]
    os.makedirs(a.out, exist_ok=True)
    dest = os.path.join(a.out, f"{a.slug}-banner.png")
    with open(dest, "wb") as f:
        f.write(urllib.request.urlopen(url, timeout=30).read())
    print(dest)
    print("LOOK AT IT before sharing: the photo area must not be black.")


if __name__ == "__main__":
    main()
