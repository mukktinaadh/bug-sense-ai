"""Orchestrator for BugSense AI deterministic workflow using LangGraph."""

import json
from datetime import datetime
from typing import Optional
from langgraph.graph import StateGraph, END

from bugsense.agents import (
    TriageAgent,
    LogAnalystAgent,
    ReproductionAgent,
    FixPlannerAgent,
    CriticAgent,
)
from bugsense.models import (
    BugReport,
    FinalOutput,
    BugSummary,
    Evidence,
    ReproductionResult,
    RootCause,
    PatchPlan,
    GraphState
)


from bugsense.config import logger

class TraceLogger:
    """Log workflow steps for traceability."""

    def __init__(self):
        self.entries: list[dict] = []

    def log(self, agent: str, message: str):
        entry = {
            "timestamp": datetime.now().isoformat(),
            "agent": agent,
            "message": message,
        }
        self.entries.append(entry)
        # Use production standard logger instead of print
        logger.info(f"[{agent}] {message}")

    def get_trace(self) -> list[dict]:
        return self.entries


class Orchestrator:
    """Orchestrate the multi-agent bug diagnosis workflow using LangGraph."""

    def __init__(self):
        self.tracer = TraceLogger()
        self.triage_agent = TriageAgent()
        self.log_analyst = LogAnalystAgent()
        self.repro_agent = ReproductionAgent()
        self.fix_planner = FixPlannerAgent()
        self.critic = CriticAgent()
        
        workflow = StateGraph(GraphState)
        workflow.add_node("triage", self.node_triage)
        workflow.add_node("log_analysis", self.node_log_analysis)
        workflow.add_node("reproduce", self.node_reproduce)
        workflow.add_node("fix_plan", self.node_fix_plan)
        workflow.add_node("critic", self.node_critic)
        workflow.add_node("format_output", self.node_format_output)
        
        workflow.set_entry_point("triage")
        workflow.add_edge("triage", "log_analysis")
        workflow.add_edge("log_analysis", "reproduce")
        workflow.add_edge("reproduce", "fix_plan")
        workflow.add_edge("fix_plan", "critic")
        workflow.add_edge("critic", "format_output")
        workflow.add_edge("format_output", END)
        
        self.graph = workflow.compile()

    def node_triage(self, state: GraphState) -> dict:
        self.tracer.log("TRIAGE", f"Parsing bug report: {state['bug_report'].title}")
        triage_out = self.triage_agent.run(state["bug_report"])
        return {"triage_output": triage_out}

    def node_log_analysis(self, state: GraphState) -> dict:
        self.tracer.log("LOG_ANALYST", "Analyzing log content")
        log_out = self.log_analyst.run(state["log_content"])
        return {"log_output": log_out}

    def node_reproduce(self, state: GraphState) -> dict:
        self.tracer.log("REPRO_AGENT", "Generating reproduction script")
        repro_out = self.repro_agent.run(
            state["triage_output"], 
            state["log_output"], 
            state.get("output_dir", ".")
        )
        self.tracer.log("REPRO_AGENT", f"Status: {repro_out.status}")
        return {"repro_output": repro_out}

    def node_fix_plan(self, state: GraphState) -> dict:
        self.tracer.log("FIX_PLANNER", "Analyzing root cause and patch strategy")
        fix_out = self.fix_planner.run(
            state["triage_output"], 
            state["log_output"], 
            state["repro_output"]
        )
        return {"fix_output": fix_out}

    def node_critic(self, state: GraphState) -> dict:
        self.tracer.log("CRITIC", "Validating workflow outputs")
        critic_out = self.critic.run(
            state["triage_output"], 
            state["log_output"], 
            state["repro_output"], 
            state["fix_output"]
        )
        return {"critic_output": critic_out}
        
    def node_format_output(self, state: GraphState) -> dict:
        triage = state["triage_output"]
        log = state["log_output"]
        repro = state["repro_output"]
        fix = state["fix_output"]
        critic = state["critic_output"]
        
        severity = "HIGH"
        if critic.final_validation == "PASS":
            severity = "MEDIUM"
        if fix.confidence >= 0.8:
            severity = "HIGH"
        elif fix.confidence >= 0.6:
            severity = "MEDIUM"
        else:
            severity = "LOW"
            
        final_output = FinalOutput(
            bug_summary=BugSummary(
                symptoms=triage.symptoms[:100],
                scope=", ".join(fix.affected_modules[:3]) or "Unknown",
                severity=severity,
            ),
            evidence=Evidence(
                log_lines=log.error_signatures[:10],
                stack_traces=log.stack_traces[:3],
            ),
            reproduction=ReproductionResult(
                steps=[
                    "Run reproduction script",
                    "Verify failure matches expected error",
                ],
                artifact_path=repro.repro_file,
                command=repro.execution_command,
                result=repro.status,
            ),
            root_cause=RootCause(
                hypothesis=fix.root_cause,
                confidence=fix.confidence,
            ),
            patch_plan=PatchPlan(
                files=fix.affected_modules,
                approach=fix.patch_strategy,
                risks=fix.risks,
            ),
            validation_plan=[
                "Unit tests for affected modules",
                "Integration tests for the fix",
                "Regression tests on core functionality",
            ],
            open_questions=critic.issues_found,
        )
        return {"final_output": final_output}

    def run(
        self,
        bug_report: BugReport,
        log_content: str,
        output_dir: str = ".",
        output_file: Optional[str] = None,
    ) -> FinalOutput:
        self.tracer.log("ORCHESTRATOR", "Starting BugSense AI workflow with LangGraph")
        
        initial_state = {
            "bug_report": bug_report,
            "log_content": log_content,
            "output_dir": output_dir,
        }
        
        final_state = self.graph.invoke(initial_state)
        final_output = final_state["final_output"]

        self.tracer.log("ORCHESTRATOR", "Workflow complete")

        if output_file:
            self._save_output(final_output, output_file)
            self.tracer.log("ORCHESTRATOR", f"Output saved to {output_file}")

        return final_output

    def _save_output(self, output: FinalOutput, filepath: str):
        with open(filepath, "w") as f:
            json.dump(output.model_dump(), f, indent=2)

    def get_trace(self) -> list[dict]:
        return self.tracer.get_trace()
