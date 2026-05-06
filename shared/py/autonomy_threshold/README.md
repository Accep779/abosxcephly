# Autonomy Threshold

Adaptive risk threshold service that determines when the system can autonomously approve an entity without human review — uses median of historical approved scores, clamped to safe bounds.

## Constructor

```python
from shared.py.autonomy_threshold.threshold import ThresholdService
from shared.py.autonomy_threshold.types import ThresholdConfig, TelemetryStore

service = ThresholdService(
    store=my_telemetry_store,  # implements TelemetryStore protocol
    config=ThresholdConfig(
        cold_start_value=25.0,
        min_clamp=10.0,
        max_clamp=40.0,
        min_decisions_before_adapting=10,
    ),
)
```

## Usage Example

```python
result = await service.get_threshold("tenant-123")

print(result.threshold)     # 25.0
print(result.source)        # ThresholdSource.COLD_START
print(result.confidence)    # "low"

# After enough human decisions accumulate:
result = await service.get_threshold("tenant-123")
print(result.threshold)     # 32.5 (adapted from history)
print(result.source)        # ThresholdSource.COMPUTED
```
