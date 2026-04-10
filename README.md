# BugSense AI: Multi-Agent Diagnosis System

BugSense AI is a production-grade, deterministic multi-agent LLM orchestrator designed to ingest bug reports and logs, execute minimal reproductions programmatically, and synthesize root-cause fixes.

**Assessment Strategy Chosen:** Option B: Log + Report Only (No Repo)

## Architecture & Agents
This system leverages a **LangGraph StateGraph** and **LangChain structured OpenAI endpoints** to manage explicit deterministic handoffs between five agents:
1. **Triage Agent**: Extracts expected vs. actual behavior and initial hypotheses from the bug report.
2. **Log Analyst**: Parses application logs for exception stack traces and state anomalies.
3. **Reproduction Agent**: Programmatically synthesizes a minimal reproduction python script, saves it to disk (`repro_test.py`), and executes it using an Execution Tool, capturing the exact terminal result.
4. **Fix Planner**: Synthesizes the generated runtime status alongside the stack traces to construct a root-cause hypothesis and patch plan.
5. **Reviewer/Critic Agent**: Challenges the confidence intervals of the generated plans to evaluate whether the fix is robust.

## Installation

```bash
# Clone the repository and install the required dependencies
pip install -e .
```

## Configuration & Secrets
In compliance with engineering best-practices, **no secrets are hard-coded**. Set up your environment variables locally (or inside a `.env` file):

```bash
export OPENAI_API_KEY="sk-YOUR-API-KEY"
```
*Note: If no API Key is provided, the application will intercept requests using an explicit `USE_MOCK_LLM` fallback proxy. This allows you to safely verify the deterministic logging and output shapes locally without requiring OpenAI credits.*

## Usage

You can trigger the end-to-end multi-agent orchestration via the CLI:
```bash
python -m bugsense.main \
  --bug-report examples/bug_report.json \
  --logs examples/logs.txt \
  --output output.json
```

## Traceability & Logs
Agent decision traces and tool calls are implemented using Python's standard `logging` module. Traces are automatically streamed to standard output (`stdout`) during execution. Each trace contains the ISO timestamp, the originating Agent ID (e.g., `[ORCHESTRATOR]`, `[REPRO_AGENT]`), and the specific tool/decision action for maximal observability.

## Deliverables
Running the application generates:
1. `output.json`: The fully structured output containing `bug_summary`, `evidence`, `reproduction`, `patch_plan`, etc.
2. `repro_test.py`: The synthesized script that the Reproduction Agent generated and successfully utilized to recreate the bug.