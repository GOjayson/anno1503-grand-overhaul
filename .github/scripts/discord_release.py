"""Announce a published release or retry its exact tag from the default branch."""

import http.client
import json
import os
from pathlib import Path
import re
from urllib.parse import quote, unquote


def request(host, method, path, headers, body=None):
    """Use a fixed HTTPS host without redirects, request logging or automatic retries."""
    connection = http.client.HTTPSConnection(host, timeout=20)
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        data = response.read()
    except (OSError, http.client.HTTPException):
        raise SystemExit(f"Could not confirm the request to {host}. Check delivery before retrying.") from None
    finally:
        connection.close()

    # Never print a raw error body, which can include webhook data.
    try:
        result = json.loads(data)
    except ValueError:
        result = None
    if response.status != 200:
        code = result.get("code") if isinstance(result, dict) else None
        detail = f", API code {code}" if type(code) is int else ""
        raise SystemExit(f"{host} returned HTTP {response.status}{detail}.")
    if not isinstance(result, dict):
        raise SystemExit(f"Invalid confirmation from {host}. Check delivery before retrying.")
    return result


def published_release(repo, event_name, event):
    if event_name == "release" and event.get("action") == "published":
        release = event.get("release")
    elif event_name == "workflow_dispatch":
        tag = event.get("inputs", {}).get("tag")
        if not isinstance(tag, str) or not tag.strip() or tag in (".", ".."):
            raise SystemExit("Supply a published release tag.")
        release = request(
            "api.github.com", "GET", f"/repos/{repo}/releases/tags/{quote(tag, safe='')}",
            {"Accept": "application/vnd.github+json", "User-Agent": "GrandOverhaul-Releases/1.0",
             "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]},
        )
        if release.get("tag_name") != tag or not release.get("published_at"):
            raise SystemExit("The requested tag does not match a published release.")
    else:
        raise SystemExit("Expected a release publication or manual dispatch.")

    if (not isinstance(release, dict) or release.get("draft") is not False
            or not isinstance(release.get("prerelease"), bool)):
        raise SystemExit("Expected a published GitHub release.")
    return release


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    release = published_release(repo, os.environ["GITHUB_EVENT_NAME"], event)
    tag = release.get("tag_name")
    title = release.get("name") or tag
    url = release.get("html_url")
    if not all(isinstance(value, str) and value.strip() for value in (tag, title, url)):
        raise SystemExit("The release must have a title, tag, and URL.")
    prefix = f"https://github.com/{repo}/releases/tag/"
    if not url.startswith(prefix) or unquote(url[len(prefix):]) != tag:
        raise SystemExit("Expected the GitHub release URL for this repository and tag.")

    webhook = os.environ.get("DISCORD_RELEASE_WEBHOOK_URL", "").strip()
    if not re.fullmatch(r"https://discord\.com/api/(?:v[0-9]+/)?webhooks/[0-9]+/[A-Za-z0-9_-]+", webhook):
        raise SystemExit("Configure the DISCORD_RELEASE_WEBHOOK_URL repository secret.")

    release_type = "Pre-release" if release["prerelease"] else "Release"
    message = {
        "allowed_mentions": {"parse": []},
        "embeds": [{
            "author": {"name": f"Anno 1503 Grand Overhaul · {release_type}"},
            "title": title[:256],
            "url": url,
            "fields": [{"name": "Version", "value": tag[:1024]}],
        }],
    }
    receipt = request(
        "discord.com", "POST", webhook.removeprefix("https://discord.com") + "?wait=true",
        {"Content-Type": "application/json", "User-Agent": f"DiscordBot (https://github.com/{repo}, 1.0)"},
        body=json.dumps(message).encode("utf-8"),
    )
    if not re.fullmatch(r"[1-9][0-9]*", str(receipt.get("id", ""))):
        raise SystemExit("Missing Discord message ID. Check delivery before retrying.")
    print("Discord confirmed the announcement with a message ID.")


if __name__ == "__main__":
    main()
