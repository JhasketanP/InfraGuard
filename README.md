# InfraGuard

**Automated server health monitoring and recovery for a single host**

A stopped application can go unnoticed between manual checks. InfraGuard samples the host independently of the browser, records sustained breaches and can restart a bundled HTTP demo after verifying that it stopped. The dashboard keeps the original incident, each recovery decision and the final outcome available for review.

![Live Linux dashboard after a controlled outage. Hostname hidden.](assets/overview.png)

The screenshot shows a local drill at a two-second interval with automatic recovery enabled. A fresh installation starts with an empty database, five-second sampling and recovery disabled.

## Design

```mermaid
flowchart TD
    H[Host resources and services] --> A[Python agent]
    A --> E[Threshold checks]
    E --> I[Incident manager]
    I --> R[Recovery policy]
    R -->|Allowlisted restart| D[Demo HTTP server]
    D -->|Health probe| A
    A --> S[(SQLite WAL)]
    I --> S
    R --> S
    S --> U[Streamlit dashboard]
    U -->|Manual request| S
    U --> C[JSON settings]
    C --> A
```

- **Platform engineering** provides a repeatable local setup, shared configuration and a self-service dashboard with narrowly scoped controls.
- **Operations** combines psutil resource counters, process snapshots, systemd or Windows service state, and standalone health reports.
- **Reliability engineering** ties each verified restart to an incident and separates time to detect from time to restore. Plotly charts and CSV exports support follow-up analysis.

| Path | Responsibility |
| --- | --- |
| agent.py, core/ | Sampling, alert policy, incident lifecycle, SQLite and recovery |
| app.py, views/ | Eight pages for live monitoring, configuration and reports |
| config.json, .streamlit/ | Agent policy, theme and loopback binding |
| scripts/ | Python demo, failure trigger, Bash and PowerShell checks |
| tests/, .github/workflows/ | Pytest suite and Linux CI |
| data/, logs/, reports/ | Local state, rotating agent logs and host reports |
| assets/ | Dashboard screenshot |

## Install

Use Python 3.10 or newer. Python 3.12 is the tested version. Run commands from the extracted InfraGuard directory. Keep all terminals on the same host and in the same environment.

### Ubuntu or WSL2

Install python3-venv if your distribution omits it.

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

### Windows Command Prompt

```bat
python -m venv venv
venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

In PowerShell use ` .\venv\Scripts\Activate.ps1` if permitted. For Windows services use their internal names, for example sshd. WSL reports its Linux environment. Without systemd, Linux service states appear as Unknown.

## Run a controlled outage

Activate the same environment in each new terminal. No administrator privileges are required.

1. In terminal A start `python scripts/demo_service.py`. Visit http://127.0.0.1:18761/health and confirm **infraguard-ok**.
2. In terminal B start `python agent.py`. Keep it running. It reserves loopback port 18762 to prevent duplicate agents.
3. In terminal C start `streamlit run app.py`. Open http://127.0.0.1:8501 and wait for **Service Health → demo → Running**. A healthy baseline is required.
4. In **Settings** keep demo in the allowlist, enable **Automatic recovery**, clear **Dry run** and save. Wait one sampling interval.
5. In terminal D run `python scripts/simulate_failure.py`. The demo closes its own listener and records its shutdown time. Terminal A exits. No process is killed.
6. After two stopped samples, check **Recovery History** for the restart and HTTP verification. In **Incident Management** find the same ID with severity CRITICAL and status RESOLVED. The next service sample should show Running. Fast recovery can finish between browser refreshes.
7. Open **Reports** and export the incident and recovery CSVs. Close the browser and reopen it to verify that the agent keeps sampling.
8. For cleanup, disable automatic recovery, enable dry run and save. Stop the agent with Ctrl+C before running the failure script again to stop the recovered child. Stop Streamlit with Ctrl+C. Start the demo before the agent on the next run.

For a manual drill leave automatic recovery off and clear dry run. After the incident opens, use **Request demo restart** in Service Health. With dry run enabled the request only records a decision. If retries fail, inspect logs/demo.log and the port, correct the issue and start the demo manually. A healthy observation closes the incident.

## Policy and measurements

| Setting | Default | Meaning |
| --- | --- | --- |
| cpu, memory, disk | 70/90, 75/90, 80/95 | Inclusive warning and critical percentages |
| interval, breaches | 5 s, 2 | Target sampling interval and consecutive breaches |
| alert_cooldown | 120 s | Suppress recurrent warning notifications. Preserve critical alerts and label repeat outages |
| services | demo, nginx, ssh, mysql | Missing services do not trigger outages. Keep services listed until resolved |
| automatic, dry_run, allowlist | false, true, demo | Only the bundled demo can be launched |
| max_attempts, retry_seconds | 3, 15 s | Per-incident attempt limit and minimum gap between starts |
| retention_days | 14 | Hourly pruning of old samples, events, recovery records and resolved incidents |

Settings are validated and saved by atomic file replacement. The agent reloads them each cycle. Check logs/agent.log for sampling errors. Start times can drift if service checks are slow. Process CPU needs two observations and can exceed 100% on multicore machines. Network rates use monotonic time and byte deltas. Disk I/O values are cumulative counters.

MTTD uses known simulated shutdown times only. MTTR averages detection-to-resolution seconds across resolved incidents. Recovery rate counts verified restarts among terminal recovery outcomes. Missing denominators display N/A. Incident summary cards cover retained history before table filters. Reports use the selected time window. Alerts appear locally in the dashboard and logs.

## Tests and diagnostics

```bash
python -m pytest -v
bash scripts/health_check.sh
```

On Windows use ` .\scripts\health_check.ps1` in PowerShell. Reports may contain private host information. Check reports/ locally and keep it out of Git.

Linux verification covered pytest, the Bash report, agent and dashboard startup, all eight browser pages and an actual loopback shutdown and restart. Automated recovery tests mock the process launcher. Windows, WSL2 and real systemd-managed services still need platform testing. CI runs on push and pull request when enabled.

## Boundaries and next steps

Run on a trusted local machine with a private writable project directory. The dashboard has no authentication. Keep it on loopback and run as an ordinary user. Protect the database, configuration, scripts and exported CSVs. Review text fields before opening CSV files in spreadsheets. OS services are read-only and require separate operator action. The demo health response checks availability only.

This single-host prototype keeps breach counters in memory and loads selected report rows into memory. An agent restart resets healthy baselines. A dropped service configuration can leave an incident open until monitoring resumes. Future work includes durable baselines, maintenance windows, paginated exports and authenticated notification delivery.

MIT license. See [LICENSE](LICENSE).
