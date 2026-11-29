"""Shared intervals.icu activity type groups."""

RUN_ACTIVITY_TYPES = frozenset({"Run", "TrailRun", "VirtualRun"})
# Fueling (carbohydrate) analysis covers rides only.
FUELING_EXCLUDED_ACTIVITY_TYPES = RUN_ACTIVITY_TYPES | {"WeightTraining"}
