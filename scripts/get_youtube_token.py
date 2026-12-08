"""One-time LOCAL helper: get the YOUTUBE_REFRESH_TOKEN for GitHub Actions.

Run it on your own computer (it opens a browser for Google sign-in):

    pip install google-auth-oauthlib google-api-python-client
    python scripts/get_youtube_token.py --client-secrets ~/Downloads/client_secret_XXXX.json
    # or, without the JSON file:
    python scripts/get_youtube_token.py --client-id XXX.apps.googleusercontent.com --client-secret YYY

Sign in with the Google account that owns the channel (pick the Brand Account if your channel
uses one). The script prints the three values to paste into GitHub -> Settings -> Secrets.
Nothing is written to disk.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--client-secrets", type=Path, help="OAuth client JSON downloaded from Google Cloud (Desktop app)")
    parser.add_argument("--client-id", default=os.environ.get("YOUTUBE_CLIENT_ID"))
    parser.add_argument("--client-secret", default=os.environ.get("YOUTUBE_CLIENT_SECRET"))
    parser.add_argument("--port", type=int, default=0, help="local redirect port (0 = random free port)")
    args = parser.parse_args()

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("Install the dependency first:  pip install google-auth-oauthlib google-api-python-client")
        return 1

    if args.client_secrets:
        config = json.loads(args.client_secrets.expanduser().read_text())
        section = config.get("installed") or config.get("web") or {}
        client_id, client_secret = section.get("client_id"), section.get("client_secret")
    else:
        client_id = args.client_id or input("OAuth client ID: ").strip()
        client_secret = args.client_secret or input("OAuth client secret: ").strip()
    if not client_id or not client_secret:
        print("A client ID and client secret are required (see README, 'YouTube OAuth credentials').")
        return 1

    flow = InstalledAppFlow.from_client_config(
        {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        },
        SCOPES,
    )
    # access_type=offline + prompt=consent guarantees Google returns a refresh token.
    creds = flow.run_local_server(
        port=args.port,
        access_type="offline",
        prompt="consent",
        authorization_prompt_message="\nOpening your browser for Google sign-in. If it does not open, visit:\n{url}\n",
        success_message="Done - you can close this tab and return to the terminal.",
    )
    if not creds.refresh_token:
        print("Google did not return a refresh token. Remove the app's access at "
              "https://myaccount.google.com/permissions and run this script again.")
        return 1

    channel = None
    try:
        from googleapiclient.discovery import build

        youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
        items = youtube.channels().list(part="snippet", mine=True).execute().get("items", [])
        channel = items[0]["snippet"]["title"] if items else None
    except Exception as exc:  # informational only
        print(f"(could not look up the channel name: {exc})")

    print("\n" + "=" * 70)
    if channel:
        print(f"Authorised for YouTube channel: {channel}")
    else:
        print("Authorised, but no YouTube channel was found for this account - create one first.")
    print("Add these three repository secrets (GitHub -> Settings -> Secrets and variables -> Actions):\n")
    print(f"YOUTUBE_CLIENT_ID      = {client_id}")
    print(f"YOUTUBE_CLIENT_SECRET  = {client_secret}")
    print(f"YOUTUBE_REFRESH_TOKEN  = {creds.refresh_token}")
    print("=" * 70)
    print("Keep these private. Do not commit them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
