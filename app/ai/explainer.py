"""Turns a raw error into: explanation + recommended action.

Rule-based by default. Set USE_AI=true in .env to use Gemini (or Claude).
PRIVACY: only send the error text + item name to the AI, never business data.
"""
import json
import time
import requests
from app import config
from app.models import Alert

RULES = [
    (["credential", "password", "token expired", "invalid_grant"],
     "The data source login (credentials) is expired or wrong.",
     "Update the credentials in the dataset settings or gateway, then retry the refresh."),
    (["timeout", "timed out"],
     "The data source took too long to respond.",
     "Check the source system load, optimise the query, or increase the timeout."),
    (["gateway", "offline"],
     "The on-premises data gateway is not reachable.",
     "Check the gateway machine and service is running, then retry."),
    (["column", "not found", "schema"],
     "A column or table in the source has changed or is missing.",
     "Check recent source changes and update the query or mapping in the model."),
    (["capacity", "throttl"],
     "The capacity is overloaded.",
     "Move heavy jobs to off-peak hours or scale the capacity up."),
]

# Remembers AI answers so the same error is not sent to the AI again
_CACHE: dict = {}

# If the AI fails once, skip it for a while (avoids waiting on every alert)
_AI_FAILED_AT: float = 0.0
AI_PAUSE_SECONDS = 300
AI_TIMEOUT_SECONDS = 20


def _rule_based(alert: Alert) -> tuple[str, str]:
    text = (alert.raw_error + " " + alert.message).lower()
    for keywords, why, fix in RULES:
        if any(k in text for k in keywords):
            return why, fix
    if alert.module == "capacity":
        return ("Capacity usage is high; one heavy item is using most of the compute.",
                "Check the top item in the Capacity Metrics app, optimise it, or move it to off-peak hours.")
    if "took" in alert.message:
        return ("The refresh ran much slower than usual, often due to more data or a slow source.",
                "Compare row counts with earlier runs and check the source system performance.")
    return ("Reason not recognised from the error text.",
            "Open the item's refresh/run details and check the full error message.")


def _build_prompt(alert: Alert) -> str:
    return (
        "You are a Power BI / Microsoft Fabric admin assistant. "
        "Explain in 1 simple sentence why this happened, and give 1 short fix. "
        'Reply ONLY as JSON: {"explanation": "...", "action": "..."}\n\n'
        f"Module: {alert.module}\nItem: {alert.item_name}\n"
        f"Message: {alert.message}\nError: {alert.raw_error}\n"
        f"Failures so far: {alert.failure_count}"
    )


def _parse_json(text: str) -> tuple[str, str]:
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    data = json.loads(text)
    return data["explanation"], data["action"]


def _gemini(alert: Alert) -> tuple[str, str]:
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"{config.GEMINI_MODEL}:generateContent")
    resp = None
    for attempt in range(3):                      # try up to 3 times
        resp = requests.post(
            url,
            headers={"x-goog-api-key": config.GEMINI_API_KEY,
                     "Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": _build_prompt(alert)}]}],
                "generationConfig": {"responseMimeType": "application/json",
                                     "maxOutputTokens": 300},
            },
            timeout=AI_TIMEOUT_SECONDS,
        )
        if resp.status_code in (429, 503):        # busy or rate limit
            time.sleep(2 * (attempt + 1))         # wait 2s, 4s, 6s
            continue
        resp.raise_for_status()
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        return _parse_json(text)
    raise RuntimeError(f"Gemini still busy after 3 tries (status {resp.status_code})")


def _claude(alert: Alert) -> tuple[str, str]:
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": config.ANTHROPIC_API_KEY,
                 "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={"model": config.AI_MODEL, "max_tokens": 300,
              "messages": [{"role": "user", "content": _build_prompt(alert)}]},
        timeout=AI_TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    return _parse_json(resp.json()["content"][0]["text"])


def _ai_based(alert: Alert) -> tuple[str, str]:
    if config.AI_PROVIDER == "gemini" and config.GEMINI_API_KEY:
        return _gemini(alert)
    if config.AI_PROVIDER == "claude" and config.ANTHROPIC_API_KEY:
        return _claude(alert)
    raise RuntimeError("No API key set for the chosen AI_PROVIDER")


def _cache_key(alert: Alert) -> tuple:
    # same kind of error = same key
    return (alert.module, alert.severity, alert.raw_error[:200] or alert.item_name)


def explain(alert: Alert) -> Alert:
    global _AI_FAILED_AT
    if alert.explanation:            # already explained by its detector (e.g. report checks)
        return alert
    ai_paused = (time.time() - _AI_FAILED_AT) < AI_PAUSE_SECONDS
    try:
        if config.USE_AI and alert.severity != "info" and not ai_paused:
            key = _cache_key(alert)
            if key not in _CACHE:
                _CACHE[key] = _ai_based(alert)
            alert.explanation, alert.recommended_action = _CACHE[key]
        else:
            alert.explanation, alert.recommended_action = _rule_based(alert)
    except Exception as e:
        print(f"[AI ERROR] {e}  -> using rule-based text, AI paused for {AI_PAUSE_SECONDS}s")
        _AI_FAILED_AT = time.time()
        # AI must never break monitoring - fall back to rules
        alert.explanation, alert.recommended_action = _rule_based(alert)
    return alert
