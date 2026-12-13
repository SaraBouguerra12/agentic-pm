"""Command-line demo: log in, upload a specification and stream an answer about it."""

import json
import os
import sys
from pathlib import Path

import httpx

BASE_URL = os.environ.get("API_URL", "http://api:8000")


def main() -> None:
    if len(sys.argv) < 5:
        sys.exit("usage: python scripts/chat_demo.py <username> <password> <file> <question>")
    username, password = sys.argv[1], sys.argv[2]
    path = Path(sys.argv[3])
    question = " ".join(sys.argv[4:])

    with httpx.Client(base_url=BASE_URL, timeout=300) as client:
        login = client.post("/auth/login", data={"username": username, "password": password})
        login.raise_for_status()
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"

        thread = client.post("/threads", json={"title": "Demo"})
        thread.raise_for_status()
        thread_id = thread.json()["id"]

        with path.open("rb") as handle:
            upload = client.post(
                f"/threads/{thread_id}/documents", files={"file": (path.name, handle)}
            )
        upload.raise_for_status()
        print(f"uploaded {upload.json()['filename']}: {upload.json()['chunks']} chunks")

        with client.stream(
            "POST", f"/threads/{thread_id}/messages", json={"content": question}
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                event = json.loads(line)
                kind = event["type"]
                if kind == "status":
                    print(f"[{event['message']}]")
                elif kind == "sources":
                    for source in event["sources"]:
                        where = " > ".join(source["path"])
                        print(f"  source {source['section']} | {where} | score {source['score']}")
                elif kind == "token":
                    print(event["text"], end="", flush=True)
                elif kind == "done":
                    print("\n[done]")
                elif kind == "error":
                    print(f"\n[error] {event['message']}")


if __name__ == "__main__":
    main()
