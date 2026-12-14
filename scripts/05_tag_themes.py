"""Step 5: Tag each sampled complaint with a root-cause theme using an LLM on Groq.

* Model: openai/gpt-oss-120b on Groq's free tier (reasoning effort "low" to save tokens)
* Sends complaints in batches of 15, because the free tier allows few requests per day
* Saves each answer to data/ai/tags.jsonl as it arrives, so a run that stops
  (e.g. at the daily token limit) resumes where it left off
* Needs the GROQ_API_KEY environment variable (never printed or stored here)

Run:  .venv/Scripts/python scripts/05_tag_themes.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "ai" / "sample_500.csv"
TAGS = ROOT / "data" / "ai" / "tags.jsonl"
URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"
BATCH_SIZE = 15
PAUSE_SECONDS = 45  # keeps each minute under the 8K tokens-per-minute limit

THEMES = {
    "T01": "Dispute closed or reversed without a clear explanation",
    "T02": "Dispute or investigation slow, ignored or still unresolved",
    "T03": "Fraud or unauthorized charge claim denied",
    "T04": "Rewards, points or cashback problem",
    "T05": "Promotional offer, rate or advertised terms not honoured",
    "T06": "Unexpected fees or interest charges",
    "T07": "Account closed, frozen or credit limit cut without warning",
    "T08": "Payment processing, autopay or payment posting problem",
    "T09": "Issuer reported wrong information to credit bureaus",
    "T10": "Application denied, identity verification or new account problem",
    "T11": "Poor customer service: cannot reach a person, transferred, rude or misinformed",
    "T12": "Other or unclear",
}

SYSTEM_PROMPT = (
    "You classify US consumer complaints about credit cards by ROOT CAUSE: what the card company "
    "did or failed to do, as described by the consumer. Pick exactly one theme per complaint from "
    "this list:\n"
    + "\n".join(f"{k}: {v}" for k, v in THEMES.items())
    + "\n\nRules: choose the theme that best explains why the consumer is complaining, not just the "
    "topic. If several apply, pick the main one. Use T12 only if none fit. Text like XXXX is "
    "redacted personal data; ignore it.\n"
    'Answer with JSON only: {"results": [{"id": <complaint id>, "theme": "T01", '
    '"confidence": "high|medium|low"}, ...]} with one entry per complaint, in the same order.'
)


def call_groq(api_key: str, complaints: pd.DataFrame) -> tuple[list[dict], dict]:
    user = "\n\n".join(f"[id={r.complaint_id}]\n{r.narrative}" for r in complaints.itertuples())
    body = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
        "temperature": 0,
        "reasoning_effort": "low",
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
        "User-Agent": "cfpb-theme-tagger/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.load(resp)
    content = json.loads(data["choices"][0]["message"]["content"])
    return content["results"], data.get("usage", {})


def main() -> None:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        sys.exit("GROQ_API_KEY is not set. Set it with:  setx GROQ_API_KEY \"your-key\"  and open a new terminal.")

    sample = pd.read_csv(SAMPLE)
    done = set()
    if TAGS.exists():
        done = {json.loads(line)["complaint_id"] for line in TAGS.read_text(encoding="utf-8").splitlines() if line}
    todo = sample[~sample["complaint_id"].isin(done)]
    print(f"{len(done)} already tagged, {len(todo)} to go")

    tokens_used = 0
    for start in range(0, len(todo), BATCH_SIZE):
        batch = todo.iloc[start:start + BATCH_SIZE]
        try:
            results, usage = call_groq(api_key, batch)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code == 429:
                wait = e.headers.get("retry-after")
                print(f"Rate limited (429). Retry-after: {wait}s. Detail: {detail}")
                if wait and float(wait) <= 120:
                    time.sleep(float(wait) + 1)
                    continue
                sys.exit("Daily limit reached. Run this script again later; it resumes automatically.")
            sys.exit(f"HTTP {e.code}: {detail}")
        except (json.JSONDecodeError, KeyError) as e:
            print(f"Unreadable answer for this batch ({e}); it will be retried on the next run.")
            time.sleep(PAUSE_SECONDS)
            continue

        valid_ids = set(batch["complaint_id"])
        saved = 0
        with TAGS.open("a", encoding="utf-8") as f:
            for r in results:
                cid, theme = int(r.get("id", -1)), r.get("theme")
                if cid in valid_ids and theme in THEMES:
                    f.write(json.dumps({"complaint_id": cid, "theme_code": theme, "theme": THEMES[theme],
                                        "confidence": r.get("confidence", "unknown"), "model": MODEL}) + "\n")
                    valid_ids.discard(cid)
                    saved += 1
        tokens_used += usage.get("total_tokens", 0)
        print(f"Batch {start // BATCH_SIZE + 1}: saved {saved}/{len(batch)} "
              f"(tokens this run: {tokens_used:,}; missing ids are retried next run)")
        time.sleep(PAUSE_SECONDS)

    total = sum(1 for _ in TAGS.open(encoding="utf-8")) if TAGS.exists() else 0
    print(f"Finished this run. {total}/{len(sample)} complaints tagged. Run again to fill any gaps.")


if __name__ == "__main__":
    main()
