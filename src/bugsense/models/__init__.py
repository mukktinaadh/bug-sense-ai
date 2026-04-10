from pydantic import BaseModel, Field
from typing import Optional


class BugReport(BaseModel):
    title: str
    description: str
    expected: str
    actual: str
    environment: Optional[str] = None
    reproduction_hints: Optional[str] = None


class TriageOutput(BaseModel):
    symptoms: str
    expected: str
    actual: str
    environment: str
    initial_hypotheses: list[str] = Field(default_factory=list)


class LogAnalysisOutput(BaseModel):
    error_signatures: list[str] = Field(default_factory=list)
    stack_traces: list[str] = Field(default_factory=list)
    anomalies: list[str] = Field(default_factory=list)
    correlations: list[str] = Field(default_factory=list)


class ReproductionOutput(BaseModel):
    repro_file: str
    execution_command: str
    status: str
    output_logs: str


class FixPlannerOutput(BaseModel):
    root_cause: str
    confidence: float = Field(ge=0.0, le=1.0)
    affected_modules: list[str] = Field(default_factory=list)
    patch_strategy: str
    risks: list[str] = Field(default_factory=list)


class CriticOutput(BaseModel):
    issues_found: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    final_validation: str


class BugSummary(BaseModel):
    symptoms: str
    scope: str
    severity: str


class Evidence(BaseModel):
    log_lines: list[str] = Field(default_factory=list)
    stack_traces: list[str] = Field(default_factory=list)


class ReproductionResult(BaseModel):
    steps: list[str] = Field(default_factory=list)
    artifact_path: str
    command: str
    result: str


class RootCause(BaseModel):
    hypothesis: str
    confidence: float


class PatchPlan(BaseModel):
    files: list[str] = Field(default_factory=list)
    approach: str
    risks: list[str] = Field(default_factory=list)


class FinalOutput(BaseModel):
    bug_summary: BugSummary
    evidence: Evidence
    reproduction: ReproductionResult
    root_cause: RootCause
    patch_plan: PatchPlan
    validation_plan: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)

from typing import TypedDict

class GraphState(TypedDict, total=False):
    bug_report: BugReport
    log_content: str
    output_dir: str
    triage_output: TriageOutput
    log_output: LogAnalysisOutput
    repro_output: ReproductionOutput
    fix_output: FixPlannerOutput
    critic_output: CriticOutput
    final_output: FinalOutput
