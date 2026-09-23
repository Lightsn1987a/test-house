#!/usr/bin/env python3
"""Fetch BlenderKit assets into assets/downloads.

BlenderKit's download endpoint needs three things to hand back a file: a Bearer
API key, a scene_uuid query parameter, and a second request to the signed URL it
returns. This wraps that dance so asset acquisition is repeatable.

Usage:
    python3 scripts/fetch_blenderkit.py search "Interlocking Paver Blocks"
    python3 scripts/fetch_blenderkit.py get <asset_base_id> <file_type> <out_path>

The API key is read from BLENDERKIT_API_KEY, or from the path given in
BLENDERKIT_KEY_FILE.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
import uuid

API = "https://www.blendkit.com/api/v1/"
UA = "Mozilla/5.0"


def _key() -> str:
    key = os.environ.get("BLENDERKIT_API_KEY")
    if key:
        return key.strip()
    path = os.environ.get("BLENDERKIT_KEY_FILE", "/tmp/bk_access.key")
    with open(path) as fh:
        return fh.read().strip()


def _request(url: str, scene_uuid: str | None = None) -> bytes:
    if scene_uuid:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}scene_uuid={scene_uuid}"
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Authorization": "Bearer " + _key()}
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return resp.read()


def _json(path: str) -> dict:
    return json.loads(_request(API + path).decode())


def search(query: str, asset_type: str | None = None, page_size: int = 12) -> list:
    q = query + (f" asset_type:{asset_type}" if asset_type else "")
    q = urllib.parse.quote(q + " order:_score")
    return _json(f"search/?query={q}&page_size={page_size}")["results"]


def asset(asset_base_id: str) -> dict:
    q = urllib.parse.quote(f"asset_base_id:{asset_base_id}")
    results = _json(f"search/?query={q}")["results"]
    if not results:
        raise SystemExit(f"no asset with base id {asset_base_id}")
    return results[0]


def download(asset_base_id: str, file_type: str, out_path: str) -> int:
    """Download one file of an asset. Returns bytes written."""
    meta = asset(asset_base_id)
    if not meta.get("canDownload"):
        err = meta.get("canDownloadError") or {}
        msg = "; ".join(err.get("messages", []) or [str(err)])
        raise SystemExit(f"cannot download '{meta['name']}': {msg}")
    matches = [f for f in meta["files"] if f["fileType"] == file_type]
    if not matches:
        avail = sorted({f["fileType"] for f in meta["files"]})
        raise SystemExit(f"no {file_type} file; available: {avail}")

    scene_uuid = str(uuid.uuid4())
    # First call returns a small JSON envelope holding a signed asset URL.
    envelope = json.loads(_request(matches[0]["downloadUrl"], scene_uuid).decode())
    signed = envelope.get("filePath")
    if not signed:
        raise SystemExit(f"unexpected envelope: {envelope}")
    data = _request(signed)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as fh:
        fh.write(data)
    return len(data)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "search":
        atype = argv[3] if len(argv) > 3 else None
        for r in search(argv[2], atype):
            flag = "free" if r["isFree"] else "PAID"
            dl = "dl" if r.get("canDownload") else "--"
            print(f"{flag:4s} {dl} {r['assetType']:8s} {r['name'][:52]:54s} {r['assetBaseId']}")
        return 0
    if cmd == "get":
        if len(argv) != 5:
            print("usage: get <asset_base_id> <file_type> <out_path>")
            return 2
        n = download(argv[2], argv[3], argv[4])
        print(f"wrote {argv[4]} ({n / 1e6:.2f} MB)")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
