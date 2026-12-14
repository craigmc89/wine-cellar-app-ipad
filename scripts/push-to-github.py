#!/usr/bin/env python3
"""Create craigmc89/wine-cellar-app-ipad and push the iPad version via
the Git Data API — ONE commit per push, hence ONE Vercel deployment.

The old per-file push style made one Contents-API PUT per file, i.e.
one commit (and one Vercel deployment) per file — about 30 deployments
per push. On 11 Dec 2026 that blew through Vercel Hobby's
100-deployments-a-day limit partway through a push ("Deployment rate
limited — retry in 24 hours"), leaving the live site a whole push
behind. This version uploads only changed files as blobs, builds a
single tree and a single commit, and moves the branch ref once. A push
with no changes creates no commit and triggers no deployment.

It also handles a brand-new empty repo: the first commit has no
parent and the branch ref is created (POST) instead of patched.

Re-runnable. Usage: python3 scripts/push-to-github.py

Note on repo creation: the GitHub token is fine-grained and scoped to
specific repositories. Creating a NEW repository through the API may
be refused (403) because the token has no access to a repo that does
not exist yet. If that happens the script prints REPO_CREATE_FAILED
and stops — the local folder is still complete and ready, and the
repo can be created in the GitHub web UI (New repository, name
wine-cellar-app-ipad, Public, no README), after which re-running
this script pushes into it. The token also needs Contents Read and
write on the new repo before the push can succeed.
"""
import base64
import hashlib
import json
import sys
import urllib.request
import urllib.error

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

OWNER = "craigmc89"
REPO = "wine-cellar-app-ipad"
BRANCH = "main"
API = "https://api.github.com"
BASE = "/home/hatch/workspace/wine-cellar-app-ipad"

FILES = [
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "next.config.js",
    "vercel.json",
    ".gitignore",
    ".env.example",
    "README.md",
    "PATCHES.md",
    "middleware.ts",
    "app/layout.tsx",
    "app/login/page.tsx",
    "app/api/auth/route.ts",
    "app/api/state/route.ts",
    "app/api/fetch/route.ts",
    "app/api/fetch-blob/route.ts",
    "app/api/search/route.ts",
    "app/api/scores/route.ts",
    "app/api/drinkers/route.ts",
    "app/api/barcode/route.ts",
    "lib/auth.ts",
    "lib/db.ts",
    "lib/search-server.js",
    "public/index.html",
    "public/icon-512.png",
    "public/icon-192.png",
    "public/apple-touch-icon.png",
    "public/favicon.svg",
    "public/manifest.webmanifest",
    "scripts/push-to-github.py",
    "scripts/patch-frontend.py",
    "scripts/patch-premium.py",
    "scripts/patch-notebook.py",
    "scripts/patch-drinkers.py",
    "scripts/patch-labelscan.py",
    "scripts/patch-ocr-accuracy.py",
    "scripts/patch-ocr-fragments.py",
    "scripts/patch-ocr-grape.py",
    "scripts/patch-ocr-ui-chrome.py",
    "scripts/patch-ipad.py",
    "scripts/snippets/barcode-sheet.html",
    "scripts/snippets/barcode.js",
    "scripts/snippets/premium.css",
    "scripts/snippets/price-chart.js",
    "scripts/snippets/notebook.css",
    "scripts/snippets/notebook.js",
    "scripts/snippets/drinkers.css",
    "scripts/snippets/drinkers.js",
    "scripts/snippets/labelscan.js",
    "scripts/snippets/ipad.css",
    "scripts/snippets/ipad.js",
    "scripts/patch-chips.py",
    "scripts/patch-rec-price.py",
    "scripts/snippets/rec-price-deadline.js",
    "scripts/snippets/chips.css",
    "scripts/patch-design2.py",
    "scripts/snippets/design2.css",
    "scripts/snippets/design2.js",
    "scripts/patch-tonight-chips.py",
    "scripts/snippets/tonight-chips.css",
    "scripts/patch-readd.py",
    "scripts/snippets/readd.css",
    "scripts/snippets/readd.js",
    "scripts/patch-merge.py",
    "scripts/snippets/merge.js",
    "scripts/patch-search2.py",
    "scripts/snippets/search2.css",
    "scripts/snippets/search2.js",
    "lib/search-cache.ts",
    "lib/net-guard.ts",
]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def call(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    add_surrogate_to_request(request, "custom.github", allowed_hosts=["api.github.com"])
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=60) as response:
        return response.status, read_json_response(response)


def blob_sha(content: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()


def main():
    status, me = call("GET", f"{API}/user")
    print(f"auth: login={me.get('login')} (HTTP {status})")

    # Create the repo (fine-grained tokens may refuse this; 422 means it exists).
    try:
        status, repo = call("POST", f"{API}/user/repos", {
            "name": REPO,
            "description": "Wine Cellar dashboard, iPad version — same cellar as the phone app (wine-cellar-app), same password, same Postgres database, with a tablet layout: sidebar, bottle grid, detail side panel.",
            "private": False,
            "auto_init": False,
        })
        print(f"repo created: {repo.get('full_name')} (HTTP {status}) default_branch={repo.get('default_branch')}")
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:500]
        print(f"repo create HTTP {e.code}: {body}")
        if e.code == 422 and "already exists" in body:
            print("repo already exists, continuing with upload")
        else:
            # Maybe the repo exists but creation failed for another reason.
            try:
                status, repo = call("GET", f"{API}/repos/{OWNER}/{REPO}")
                print(f"repo already exists at {repo.get('full_name')}, continuing with upload")
            except urllib.error.HTTPError:
                print("REPO_CREATE_FAILED — the token cannot create this repo.")
                print("Create it in the GitHub web UI (New repository, name")
                print("wine-cellar-app-ipad, Public, no README), give the token")
                print("Contents Read and write on it, then re-run this script.")
                print("The local folder is complete and ready to push.")
                sys.exit(2)

    # Current branch head and its tree (recursive, so we can skip unchanged files).
    # A brand-new empty repo has no branch ref yet — first commit has no parent.
    # Note: the Git Data API refuses all writes on an empty repo (409 "Git
    # Repository is empty"), so the very first file goes in through the
    # Contents API, which creates the initial commit and the branch; the
    # remaining files then go in as one Git Data API commit as usual.
    head_sha = None
    base_tree = None
    remote_blobs = {}
    try:
        _, ref = call("GET", f"{API}/repos/{OWNER}/{REPO}/git/ref/heads/{BRANCH}")
        head_sha = ref["object"]["sha"]
        _, head_commit = call("GET", f"{API}/repos/{OWNER}/{REPO}/git/commits/{head_sha}")
        base_tree = head_commit["tree"]["sha"]
        _, tree = call("GET", f"{API}/repos/{OWNER}/{REPO}/git/trees/{base_tree}?recursive=1")
        remote_blobs = {t["path"]: t["sha"] for t in tree.get("tree", []) if t.get("type") == "blob"}
    except urllib.error.HTTPError as e:
        if e.code in (404, 409):
            # 404: no such ref; 409: "Git Repository is empty" — either
            # way the repo has no commits yet and the first commit
            # creates the main branch.
            print("repo is empty — creating the first commit via the Contents API")
            with open(f"{BASE}/README.md", "rb") as f:
                readme = f.read()
            status, created = call("PUT", f"{API}/repos/{OWNER}/{REPO}/contents/README.md", {
                "message": "Wine Cellar iPad app — initial commit",
                "content": base64.b64encode(readme).decode(),
                "branch": BRANCH,
            })
            print(f"initial commit: {created.get('commit', {}).get('sha', '')[:7]} (HTTP {status})")
            _, ref = call("GET", f"{API}/repos/{OWNER}/{REPO}/git/ref/heads/{BRANCH}")
            head_sha = ref["object"]["sha"]
            _, head_commit = call("GET", f"{API}/repos/{OWNER}/{REPO}/git/commits/{head_sha}")
            base_tree = head_commit["tree"]["sha"]
            _, tree = call("GET", f"{API}/repos/{OWNER}/{REPO}/git/trees/{base_tree}?recursive=1")
            remote_blobs = {t["path"]: t["sha"] for t in tree.get("tree", []) if t.get("type") == "blob"}
        else:
            raise

    # Upload only changed files as blobs.
    entries = []
    for repo_path in FILES:
        with open(f"{BASE}/{repo_path}", "rb") as f:
            content = f.read()
        if remote_blobs.get(repo_path) == blob_sha(content):
            print(f"{repo_path}: unchanged")
            continue
        _, blob = call("POST", f"{API}/repos/{OWNER}/{REPO}/git/blobs", {
            "content": base64.b64encode(content).decode(),
            "encoding": "base64",
        })
        entries.append({"path": repo_path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        print(f"{repo_path}: blob {blob['sha'][:7]} ({len(content)} bytes)")

    if not entries:
        if head_sha:
            print(f"NO CHANGES — head is already {head_sha[:7]}, no commit made, no deployment triggered")
        else:
            print("NO CHANGES — nothing to push (repo still empty, unexpected)")
        return 0

    tree_payload = {"tree": entries}
    if base_tree:
        tree_payload["base_tree"] = base_tree
    _, new_tree = call("POST", f"{API}/repos/{OWNER}/{REPO}/git/trees", tree_payload)
    commit_payload = {
        "message": "Wine Cellar iPad app (%d file%s)" % (len(entries), "" if len(entries) == 1 else "s"),
        "tree": new_tree["sha"],
    }
    if head_sha:
        commit_payload["parents"] = [head_sha]
    _, commit = call("POST", f"{API}/repos/{OWNER}/{REPO}/git/commits", commit_payload)
    if head_sha:
        _, ref = call("PATCH", f"{API}/repos/{OWNER}/{REPO}/git/refs/heads/{BRANCH}", {
            "sha": commit["sha"],
            "force": False,
        })
    else:
        _, ref = call("POST", f"{API}/repos/{OWNER}/{REPO}/git/refs", {
            "ref": f"refs/heads/{BRANCH}",
            "sha": commit["sha"],
        })
    print(f"PUSHED one commit {commit['sha'][:7]} ({len(entries)} files) — https://github.com/{OWNER}/{REPO}")
    print("Vercel auto-deploys this single commit once the repo is imported.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
