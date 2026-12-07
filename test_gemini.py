"""Quick check of your Gemini key and model:  python test_gemini.py"""
import time
import requests
from app import config

if not config.GEMINI_API_KEY:
    raise SystemExit("GEMINI_API_KEY is empty in .env")

H = {"x-goog-api-key": config.GEMINI_API_KEY, "Content-Type": "application/json"}

print("1) Models available to your key:")
r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=100", headers=H, timeout=20)
print("   status:", r.status_code)
if r.ok:
    names = [m["name"].replace("models/", "") for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    for n in names:
        if "flash" in n:
            print("   -", n)

print(f"\n2) Testing model: {config.GEMINI_MODEL}")
t = time.time()
try:
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent",
        headers=H,
        json={"contents": [{"parts": [{"text": "Say hello in 3 words"}]}]},
        timeout=30,
    )
    print("   status:", r.status_code, f"({time.time() - t:.1f}s)")
    print("   reply :", r.text[:300])
except Exception as e:
    print("   FAILED:", e)
