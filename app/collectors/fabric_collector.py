"""Step 4: connect Microsoft Fabric monitoring data.

TODO (do this later):
- Use the Fabric REST API (https://api.fabric.microsoft.com/v1) to list
  pipeline / notebook runs (Job Scheduler APIs).
- Read capacity data from the Fabric Capacity Metrics app semantic model.
- Return rows in the SAME shape as data/sample/pipeline_runs.json and
  data/sample/capacity_metrics.json
"""


def get_pipeline_runs() -> list[dict]:
    raise NotImplementedError("Step 4 - not built yet")


def get_capacity_metrics() -> list[dict]:
    raise NotImplementedError("Step 4 - not built yet")
