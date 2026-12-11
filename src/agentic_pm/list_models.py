import httpx

from agentic_pm.config import get_settings

s = get_settings()
r = httpx.get(
    "https://api.groq.com/openai/v1/models",
    headers={"Authorization": f"Bearer {s.groq_api_key}"},
    timeout=30,
)
print("HTTP status:", r.status_code)
if r.status_code == 200:
    for m in sorted(r.json()["data"], key=lambda x: x["id"]):
        print(m["id"], "| context:", m.get("context_window"))
else:
    print(r.text[:300])
