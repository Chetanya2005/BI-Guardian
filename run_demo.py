"""Quick test without starting a server:  python run_demo.py"""
from app.services.monitor_service import run_checks

ICON = {"critical": "[RED]   ", "warning": "[YELLOW]", "info": "[INFO]  "}

result = run_checks()
print("=" * 60)
print(f" BI Guardian  |  health: {result['health'].upper()}  |  mode: {result['data_mode']}")
print(f" critical: {result['summary']['critical']}   warning: {result['summary']['warning']}")
print("=" * 60)
for a in result["alerts"]:
    print(f"\n{ICON[a['severity']]} {a['module'].upper()} - {a['item_name']}")
    print(f"  What      : {a['message']}")
    if a["failure_count"] > 1:
        print(f"  Repeats   : {a['failure_count']} failures in the data")
    print(f"  Why       : {a['explanation']}")
    print(f"  Fix       : {a['recommended_action']}")
