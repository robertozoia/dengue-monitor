"""Download the CDC-MINSA dengue notification CSV from datosabiertos.gob.pe.

The portal's firewall rejects anonymous clients (HTTP 418), so we send an honest
User-Agent. If the download is blocked (e.g. from a CI runner), place the CSV
manually at data/raw/dengue.csv and the rest of the pipeline works unchanged.

Usage: python -m pipeline.fetch_cases [--force]
"""
from __future__ import annotations

import hashlib
import http.client
import json
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from .config import CKAN_PACKAGE_URL, DATA, RAW, USER_AGENT

CSV_PATH = RAW / "dengue.csv"
# Committed, so scheduled runs can tell whether upstream changed without the 112 MB file.
META_PATH = DATA / "ref" / "dengue_csv.meta.json"
HIST_PATH = DATA / "cases_hist.parquet"


def _get(url: str, timeout: int = 120, attempts: int = 4):
    """GET with retries: the portal's firewall intermittently drops or rejects requests."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for i in range(attempts):
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError) as e:
            if i == attempts - 1:
                raise
            wait = 15 * 2 ** i
            print(f"  {type(e).__name__}: {e}; retrying in {wait}s")
            time.sleep(wait)


def resource_info() -> dict:
    with _get(CKAN_PACKAGE_URL) as r:
        pkg = json.load(r)["result"][0]
    csvs = [x for x in pkg["resources"] if (x.get("format") or "").lower() == "csv"]
    if not csvs:
        raise RuntimeError("No CSV resource in dengue package")
    res = csvs[0]
    return {
        "url": res["url"],
        "name": res.get("name"),
        "last_modified": res.get("last_modified") or res.get("created"),
        "size": res.get("size"),
        "metadata_modified": pkg.get("metadata_modified"),
    }


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(force: bool = False) -> bool:
    """Download if the upstream resource changed. Returns True if a new file arrived."""
    RAW.mkdir(parents=True, exist_ok=True)
    info = resource_info()
    old = json.loads(META_PATH.read_text()) if META_PATH.exists() else {}
    if not force and HIST_PATH.exists() and old.get("last_modified") == info["last_modified"]:
        print(f"unchanged upstream ({info['last_modified']}); skipping download")
        return False
    tmp = CSV_PATH.with_suffix(".part")
    print(f"downloading {info['url']} ...")
    with _get(info["url"], timeout=900) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, length=1 << 20)
    digest = sha256(tmp)
    if not force and HIST_PATH.exists() and old.get("sha256") == digest:
        tmp.unlink()
        print("content identical to previous download")
        changed = False
    else:
        tmp.replace(CSV_PATH)
        changed = True
    info.update(sha256=digest, fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    META_PATH.write_text(json.dumps(info, indent=2, ensure_ascii=False))
    print(f"ok: {CSV_PATH} sha256={digest[:12]} changed={changed}")
    return changed


if __name__ == "__main__":
    fetch(force="--force" in sys.argv)
