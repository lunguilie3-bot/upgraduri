"""Puts a new installer in the public repo "upgraduri" and writes it in manifest.json.

    python publish.py <app> <build> <version text> <file>      (env UPGRADURI_TOKEN, NOTES)

app = mybooksworld-pc | mybooksworld-android | uadocs-pc | uadocs-android
Only the last KEEP versions of each program stay; the older releases are deleted (they would only take up room).
"""
import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

REPO = os.environ.get("UPGRADURI_REPO", "lunguilie3-bot/upgraduri")
KEEP = 2
TOKEN = os.environ.get("UPGRADURI_TOKEN", "")


def gh(method, url, data=None, raw=None, ctype="application/json"):
    if not url.startswith("http"):
        url = f"https://api.github.com/repos/{REPO}{url}"
    body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
    req = urllib.request.Request(url, data=body, method=method, headers={
        "Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json", "Content-Type": ctype,
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "upgraduri"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            t = r.read()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        if e.code == 404 and method in ("GET", "DELETE"):
            return None
        raise SystemExit(f"GitHub {method} {url}: {e.code} {e.read()[:300]!r}")


def main(app, build, version, path):
    build = int(build)
    data = open(path, "rb").read()
    sha = hashlib.sha256(data).hexdigest()
    name = os.path.basename(path)
    tag = f"{app}-{build}"
    # what is new: the text given by hand, or the commit message without its technical lines
    notes = "\n".join(l for l in (os.environ.get("NOTES") or "").splitlines()
                      if not l.lower().startswith(("co-authored-by", "claude-session", "signed-off-by"))).strip()[:1500]
    old = gh("GET", f"/releases/tags/{urllib.parse.quote(tag)}")
    if old:  # the same build again: replaced
        gh("DELETE", f"/releases/{old['id']}")
        gh("DELETE", f"/git/refs/tags/{urllib.parse.quote(tag)}")
    rel = gh("POST", "/releases", {"tag_name": tag, "name": f"{app} {version}", "body": notes or version, "target_commitish": "main"})
    up = rel["upload_url"].split("{")[0] + "?" + urllib.parse.urlencode({"name": name})
    asset = gh("POST", up, raw=data, ctype="application/octet-stream")
    print("uploaded", asset["browser_download_url"])

    # manifest.json
    cur = gh("GET", "/contents/manifest.json")
    man = json.loads(base64.b64decode(cur["content"])) if cur else {"apps": {}}
    man.setdefault("apps", {})[app] = {"build": build, "version": version, "notes": notes, "url": asset["browser_download_url"],
                                      "sha256": sha, "size": len(data), "date": date.today().isoformat(), "file": name}
    body = {"message": f"{app} {version}", "content": base64.b64encode(json.dumps(man, ensure_ascii=False, indent=1).encode()).decode()}
    if cur:
        body["sha"] = cur["sha"]
    gh("PUT", "/contents/manifest.json", body)
    print("manifest updated")

    # the old versions of this program go away
    rels = [r for r in (gh("GET", "/releases?per_page=100") or []) if r["tag_name"].startswith(app + "-")]
    rels.sort(key=lambda r: int(r["tag_name"].rsplit("-", 1)[1]) if r["tag_name"].rsplit("-", 1)[1].isdigit() else 0, reverse=True)
    for r in rels[KEEP:]:
        gh("DELETE", f"/releases/{r['id']}")
        gh("DELETE", f"/git/refs/tags/{urllib.parse.quote(r['tag_name'])}")
        print("deleted", r["tag_name"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
