# durable-workflow

Demonstrates a minimal `BaseWorkflow` subclass with three activities and one human checkpoint, running against a local Temporal dev server.

**What it shows:**
- Subclassing `BaseWorkflow` and implementing `run()`
- Using `WorkflowConfig` to configure activities and timeouts
- Registering the workflow with a Temporal client
- `wait_for_approval()` pausing the workflow durably until a human signals approval
- `WorkflowResult` returning structured output

**To run:**
```bash
# Start Temporal dev server
docker run -p 7233:7233 temporalio/auto-setup:1.22.0

# Install dependencies
pip install -r requirements.txt

# Run the workflow
python durable_workflow.py
```

**Key takeaway:** `BaseWorkflow` handles all the Temporal boilerplate — signal handlers, human approval checkpoints, retry policies, and timeout configuration. Your domain logic goes in `run()`, and the workflow survives process restarts because Temporal durably persists the execution state.
