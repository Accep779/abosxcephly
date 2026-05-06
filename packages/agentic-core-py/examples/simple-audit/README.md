# simple-audit

Demonstrates two `BaseSpecialistAgent` subclasses running adversarial cross-examination via `run_cross_examination()`.

**What it shows:**
- Subclassing `BaseSpecialistAgent` and implementing `_run_reasoning_loop()`
- Wiring in `AnthropicAdapter` as the LLM client
- Running `run_cross_examination()` to get adversarial validation
- `CrossExaminationResult` with consensus risk and unresolved conflicts

**To run:**
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...
python simple_audit.py
```

**Requirements (requirements.txt):**
```
../../../../shared/py  # path to monorepo shared module
anthropic>=0.20.0
```

**Key takeaway:** Cross-examination catches blind spots that a single agent misses. The primary agent produces initial findings; the challenger reviews them and surfaces conflicts. The consensus risk score represents the weighted average of both agents' assessments.
