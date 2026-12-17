# REWIND AI

Replay a database connection incident, change the intervention minute and compare the outcome with a case from another service. REWIND AI runs a deterministic Python simulation alongside [Hindsight](https://github.com/vectorize-io/hindsight) and three local Qwen reasoning passes.

## Quick start

1. On Windows with Python 3.13, start Docker Desktop with Linux containers and NVIDIA GPU support.
2. Double-click **Open REWIND.cmd**. The first run downloads Python dependencies, Docker images and Qwen weights. Leave the setup running.
3. Open [local setup](http://127.0.0.1:8767/) to check readiness. The [investigation workspace](http://127.0.0.1:8768/) also works while models download.
4. Choose **Run full demo**. For the complete local integration, confirm that the review shows both `qwen2.5:3b` and `Local Hindsight`. Open [Hindsight](http://127.0.0.1:19999/) to inspect the `rewind-lab` bank.

For a lightweight replay, launch **start.cmd** and visit [port 8765](http://127.0.0.1:8765/). With no Hindsight environment variables set, this uses SQLite.

## What changes the outcome?

| Simulated scenario | Intervention minute | No action | Add 50 slots | Repair leak |
|---|---:|---:|---:|---:|
| Leak of two slots per minute | 23 | 127,140 | 35,040 | 6,000 |
| Traffic spike | 10 | 73,500 | 0 | 73,500 |
| Same spike after demand falls | 45 | 73,500 | 73,500 | 73,500 |

Values are rejected requests over one modeled hour. Each of 100 slots serves one request per second. Normal demand is 75 requests per second. The spike runs at 135 during minutes 10–44. Interventions take effect immediately and requests never retry. These are scenario calculations, not production measurements.

## Architecture

```mermaid
flowchart LR
    A["Checkout replay"] -->|retain outcome| H[("Hindsight · rewind-lab")]
    B["Billing replay"] -->|baseline trace| I["Investigator"]
    B -->|scenario symptoms| H
    B --> S["Capacity simulator"]
    H -->|recalled evidence| R["Reviewer"]
    I -->|hypothesis| R
    S -->|three totals| R
    R --> P["Planner"]
    P -->|advisory text| D["Incident report"]
    S -->|calculated decision| D
    classDef memory fill:#123d39,color:#b9ffec,stroke:#55d4b3
    classDef model fill:#28254c,color:#ebe6ff,stroke:#a398e5
    class H memory
    class I,R,P model
```

The investigator sees a full hour of baseline rejections. The reviewer receives the previous hypothesis, recalled cases and computed totals. The planner can suggest a response. The dashboard ranks interventions using the simulator and labels model advice separately. The interactive rule-based analysis uses only the trace through the selected minute.

| Component | Responsibility |
|---|---|
| [app.py](app.py) | FastAPI replay, sensitivity analysis, retain and recall |
| [investigator.py](investigator.py) | Local model calls and Hindsight readiness check |
| [index.html](index.html) | Timeline, graph, log analysis, report and browser history |
| [local_rewind.py](local_rewind.py) | Docker setup, persistent volumes and memory smoke test |
| [launch.py](launch.py) | Starts missing local servers and reuses running ones |

## Automated walkthrough

Open [the investigation workspace](http://127.0.0.1:8768/) and choose **Run full demo**. It saves a synthetic Checkout case, retrieves related evidence for Billing, compares interventions and saves a review in this browser. The same exercise works with SQLite while Docker installs the local services. The labels identify which backend and model were actually used.

To analyze local files, expand **Investigate a log file**. The importer groups events into UTC minutes. Missing minutes break a flagged window. Use **Save baseline** to store summary statistics for the chosen service in this browser. Load the next file and select the same service to compare failure rates. **Forget baseline** removes the saved statistics. Raw log messages are never submitted to the model. The log comparison is independent of the simulated Checkout walkthrough.

## Unattended checks

With Docker Desktop running, double-click **Open REWIND.cmd** first. To start a new 30-minute check from the project directory on Windows, run `python watch_setup.py`. It writes `Setup status.md` in that directory by default, temporarily prevents idle sleep, checks the dashboard and local containers, and retries missing REWIND downloads. Let one monitor finish before starting another. A running pull process does not guarantee progress. Setup can continue after monitoring ends. Live memory and review checks depend on completed downloads. The check uses synthetic data only.

## Local services

On Windows with Python 3.13, start Docker Desktop and double-click **Open REWIND.cmd**. The launcher reuses running services and opens the investigation workspace at http://127.0.0.1:8768/. It installs missing Python dependencies locally. Start only the offline replay with start.cmd at http://127.0.0.1:8765/.

The local setup at http://127.0.0.1:8767/ uses Docker Desktop with Linux containers and NVIDIA GPU support. A fresh setup downloads several GB of images and model weights. It uses a private Docker network and named volumes for the model and database. The setup retains a synthetic Checkout incident and checks recall before enabling local Hindsight. SQLite cases stay separate. Check launch-8767.log if startup fails.

Select **Run investigation** to review all 60 minutes. The investigator receives the baseline series without the selected fault. A reviewer sees its hypothesis, retrieved cases and simulated outcomes. A planner then proposes an action. These are three passes through Qwen 2.5 3B when available. Without the model, the workspace explicitly shows an offline summary. No infrastructure changes are made by these recommendations.

1. Retain the default synthetic Checkout leak.
2. Switch to Billing and recall the earlier incident.
3. Change to a traffic spike. Compare rejected requests and move the intervention past minute 45 to see why timing matters.
4. Download replay JSON for per-minute results. The sensitivity sweep shifts the entire traffic profile by each integer from −20 to +20 requests/s.

The local launcher clears inherited cloud credentials. SQLite matches exact symptoms in cases.db. Hindsight uses a separate bank. Startup tests, the automated walkthrough and individual memory operations can write synthetic data. Browser review history and saved log baselines stay local to the browser origin. The simulator knows the scenario and uses it to query memory, so recall is not an independent diagnosis.

This version compares predefined actions using a deterministic capacity model. Recalled notes do not change the math. No live log ingestion or autonomous decisions yet.

## Verification

From PowerShell in this directory after setup, run
```powershell
$env:PYTHONPATH = "$PWD\vendor"
python -m unittest -v
python launch.py --check
```

The unit tests use mocked remote calls. For a live test, run the walkthrough, open the Memory node and check for Checkout evidence while Billing is selected. Review the calculated decision against the table above.
