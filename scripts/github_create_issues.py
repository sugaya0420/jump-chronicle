"""Create the initial GitHub issues from .github/issues/initial_issues.json (skip titles that already exist).
Requires `gh` authenticated with issues:write on the repository."""
import json
import subprocess
import sys
from pathlib import Path

REPO = "sugaya0420/jump-chronicle"
ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    issues = json.loads((ROOT / ".github/issues/initial_issues.json").read_text(encoding="utf-8"))
    existing = set()
    page = 1
    while True:
        out = subprocess.run(["gh", "api", f"repos/{REPO}/issues?state=all&per_page=100&page={page}", "--jq", ".[].title"],
                             capture_output=True, text=True, check=True).stdout.splitlines()
        existing |= set(out)
        if len(out) < 100:
            break
        page += 1
    for it in issues:
        if it["title"] in existing:
            print("exists:", it["title"])
            continue
        subprocess.run(["gh", "api", "-X", "POST", f"repos/{REPO}/issues", "-f", f"title={it['title']}", "-f", f"body={it['body']}"],
                       check=True, capture_output=True)
        print("created:", it["title"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
