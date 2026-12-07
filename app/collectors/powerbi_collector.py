"""Step 3: connect your real Power BI workspace.

TODO (do this later):
1. Create an app registration (service principal) in Azure.
2. Ask a Fabric admin to allow service principals to use Power BI APIs.
3. Add the service principal to your workspace as Member/Viewer.
4. Fill TENANT_ID / CLIENT_ID / CLIENT_SECRET in .env
"""
import requests
from app import config

TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
PBI_SCOPE = "https://analysis.windows.net/powerbi/api/.default"
PBI_API = "https://api.powerbi.com/v1.0/myorg"


def get_token() -> str:
    resp = requests.post(
        TOKEN_URL.format(tenant=config.TENANT_ID),
        data={
            "grant_type": "client_credentials",
            "client_id": config.CLIENT_ID,
            "client_secret": config.CLIENT_SECRET,
            "scope": PBI_SCOPE,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def get_refresh_history(workspace_id: str, dataset_id: str, dataset_name: str) -> list[dict]:
    """Returns rows in the SAME shape as data/sample/refresh_history.json"""
    headers = {"Authorization": f"Bearer {get_token()}"}
    url = f"{PBI_API}/groups/{workspace_id}/datasets/{dataset_id}/refreshes?$top=20"
    resp = requests.get(url, headers=headers, timeout=30)
    resp.raise_for_status()
    rows = []
    for r in resp.json().get("value", []):
        rows.append({
            "dataset": dataset_name,
            "status": r.get("status"),
            "start_time": r.get("startTime"),
            "end_time": r.get("endTime"),
            "duration_minutes": None,   # TODO: calculate from start/end
            "error": r.get("serviceExceptionJson", ""),
        })
    return rows
