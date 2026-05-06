# threshold-demo

Demonstrates `ThresholdService` adapting from its cold-start value toward a computed median based on 15 simulated human approval decisions.

**What it shows:**
- `ThresholdService` with an in-memory `TelemetryStore` (swap for `RedisTelemetryStore` in production)
- Cold-start behaviour (threshold = 25.0 until 10 decisions are recorded)
- Adaptation after `min_decisions_before_adapting` threshold is reached
- Clamp bounds preventing runaway drift

**To run:**
```bash
pip install -r requirements.txt
python threshold_demo.py
```

**Key takeaway:** The threshold starts conservative (25.0) and only adapts after the system has seen at least `min_decisions_before_adapting` human decisions. Even then, the computed value is clamped to `[min_clamp, max_clamp]` to prevent the system from becoming either too permissive or too restrictive.
