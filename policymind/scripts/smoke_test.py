import os, requests

base = os.getenv("POLICYMIND_URL", "http://127.0.0.1:8000")
key = os.getenv("API_KEY", "")
headers = {"X-API-Key": key} if key else {}
print("Health:", requests.get(f"{base}/health", timeout=30).json())
print("Documents:", requests.get(f"{base}/api/v1/documents", headers=headers, timeout=30).json())
