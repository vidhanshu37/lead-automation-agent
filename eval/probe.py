"""One real-sized extraction request per model, with the exact error and rate-limit headers: python -m eval.probe"""
from groq import APIStatusError, Groq

import app.extract as x

print("model used when nothing is overridden:", x.MODEL)
client = Groq(timeout=20, max_retries=0)  # no retries, so the first answer is visible
messages = [{"role": "system", "content": x.SYSTEM},
            {"role": "user", "content": "<message>\nNeed a website, budget 50k, within a month\n</message>"}]

for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
    try:
        r = client.chat.completions.create(model=model, messages=messages, temperature=0,
                                           reasoning_effort="low", response_format={"type": "json_object"})
        print(model, "OK, tokens used:", r.usage.total_tokens)
    except APIStatusError as e:
        print(model, "FAILED", e.status_code, e.message[:500])
        print({k: v for k, v in e.response.headers.items() if "ratelimit" in k.lower() or "retry" in k.lower()})