"""Agents for BugSense AI using LangChain/OpenAI."""

import os
import json
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field

from bugsense.config import USE_MOCK_LLM, BUGSENSE_MODEL, logger
from bugsense.models import (
    BugReport,
    TriageOutput,
    LogAnalysisOutput,
    ReproductionOutput,
    FixPlannerOutput,
    CriticOutput,
)
from bugsense.tools import ExecutionTool

MODEL_NAME = BUGSENSE_MODEL

class MockChatOpenAI:
    def __init__(self, model, temperature=0):
        self.model = model
    def with_structured_output(self, schema):
        def _mock_invoke(prompt_values):
            logger.info(f"Using Mock LLM for schema: {schema.__name__}")
            if schema.__name__ == "TriageOutput":
                return schema(symptoms="API returns 500 error on null user_id", expected="Return empty list or error", actual="500 Internal Server Error", environment="App")
            if schema.__name__ == "LogAnalysisOutput":
                return schema(error_signatures=["ValueError: Cannot compare User.id with None"], stack_traces=["Traceback (most recent call last):\nValueError: Cannot compare User.id with None"])
            if schema.__name__ == "GeneratedCode":
                return schema(code="import sys\ndef reproduce():\n    raise ValueError('Cannot compare User.id with None')\nif __name__ == '__main__':\n    try:\n        reproduce()\n    except Exception as e:\n        print(e)\n        sys.exit(1)\n    sys.exit(0)")
            if schema.__name__ == "FixPlannerOutput":
                return schema(root_cause="Null value passed to SQLAlchemy", confidence=0.95, affected_modules=["api/users.py"], patch_strategy="Add None check")
            if schema.__name__ == "CriticOutput":
                return schema(final_validation="PASS")
            return schema()
        return RunnableLambda(_mock_invoke)

def get_chat_model(model_name: str, temperature: float = 0):
    if USE_MOCK_LLM:
        return MockChatOpenAI(model=model_name, temperature=temperature)
    return ChatOpenAI(model=model_name, temperature=temperature)

class TriageAgent:
    """Parse bug report and extract structured information using LLM."""
    
    def __init__(self):
        self.llm = get_chat_model(model_name=MODEL_NAME, temperature=0).with_structured_output(TriageOutput)
        self.prompt = PromptTemplate.from_template(
            "You are an expert software triage engineer.\n"
            "Analyze the following bug report and extract structured information, including symptoms, expected behavior, actual behavior, environment, and up to 3 initial hypotheses for the root cause.\n\n"
            "Bug Report Details:\n"
            "Title: {title}\n"
            "Description: {description}\n"
            "Expected: {expected}\n"
            "Actual: {actual}\n"
            "Environment: {environment}\n"
            "Hints: {hints}\n"
        )

    def run(self, bug_report: BugReport) -> TriageOutput:
        chain = self.prompt | self.llm
        return chain.invoke({
            "title": bug_report.title,
            "description": bug_report.description,
            "expected": bug_report.expected,
            "actual": bug_report.actual,
            "environment": bug_report.environment or "Unknown",
            "hints": bug_report.reproduction_hints or "None"
        })

class LogAnalystAgent:
    """Analyze logs and extract signatures using LLM."""
    
    def __init__(self):
        self.llm = get_chat_model(model_name=MODEL_NAME, temperature=0).with_structured_output(LogAnalysisOutput)
        self.prompt = PromptTemplate.from_template(
            "You are an expert site reliability engineer analyzing application logs.\n"
            "Extract any error signatures, stack traces, anomalies (warnings, retries), and find correlations between the errors and stack traces.\n\n"
            "Log Content:\n{log_content}\n"
        )

    def run(self, log_content: str) -> LogAnalysisOutput:
        lines = log_content.split('\n')
        truncated_log = '\n'.join(lines[-1000:])
        chain = self.prompt | self.llm
        return chain.invoke({"log_content": truncated_log})

class GeneratedCode(BaseModel):
    code: str = Field(description="The executable python generated to reproduce the bug.")

class ReproductionAgent:
    """Generate and execute minimal reproducible test."""
    
    def __init__(self):
        self.llm = get_chat_model(model_name=MODEL_NAME, temperature=0).with_structured_output(GeneratedCode)
        self.prompt = PromptTemplate.from_template(
            "You are an expert test engineer. Synthesize the provided bug symptoms, traces, and expected behavior to generate a minimal reproducible python script.\n"
            "The script MUST attempt to perform an action mimicking the actual bug using requests, mock functions, or dummy classes that reproduce the ValueError or matching exception described.\n"
            "Return ONLY the python code for the script.\n\n"
            "Symptoms: {symptoms}\n"
            "Traces: {traces}\n"
            "Hypotheses: {hypotheses}\n"
        )
        self.executor = ExecutionTool()

    def run(self, triage_output: TriageOutput, log_output: LogAnalysisOutput, output_dir: str = ".") -> ReproductionOutput:
        chain = self.prompt | self.llm
        traces = " ".join(log_output.stack_traces)
        hypotheses = " ".join(triage_output.initial_hypotheses)
        
        generated: GeneratedCode = chain.invoke({
            "symptoms": triage_output.symptoms,
            "traces": traces,
            "hypotheses": hypotheses,
        })
        
        repro_file = f"{output_dir}/repro_test.py"
        with open(repro_file, "w") as f:
            f.write(generated.code)
            
        returncode, stdout, stderr = self.executor.run_python(repro_file)
        status = "FAIL" if returncode != 0 else "PASS"
        output_logs = stdout + stderr
        
        return ReproductionOutput(
            repro_file=repro_file,
            execution_command=f"python {repro_file}",
            status=status,
            output_logs=output_logs[:2000],
        )

class FixPlannerAgent:
    """Generate root cause hypothesis and patch plan."""
    
    def __init__(self):
        self.llm = get_chat_model(model_name=MODEL_NAME, temperature=0).with_structured_output(FixPlannerOutput)
        self.prompt = PromptTemplate.from_template(
            "You are an expert software developer fixing a bug.\n"
            "Analyze the bug report, log analysis, and reproduction output. Return the most likely root cause (with a 0.0-1.0 confidence score), the affected modules, a patch strategy, and the potential risks of your patch.\n\n"
            "Symptoms: {symptoms}\n"
            "Logs/Traces: {traces}\n"
            "Reproduction Status: {status}\n"
            "Reproduction Output: {repro_output}\n"
        )

    def run(self, triage_output: TriageOutput, log_output: LogAnalysisOutput, repro_output: ReproductionOutput) -> FixPlannerOutput:
        chain = self.prompt | self.llm
        return chain.invoke({
            "symptoms": triage_output.symptoms,
            "traces": "\\n".join(log_output.stack_traces),
            "status": repro_output.status,
            "repro_output": repro_output.output_logs,
        })

class CriticAgent:
    """Validate reproduction accuracy and patch completeness."""
    
    def __init__(self):
        self.llm = get_chat_model(model_name=MODEL_NAME, temperature=0).with_structured_output(CriticOutput)
        self.prompt = PromptTemplate.from_template(
            "You are a strict principal engineer reviewing a bug reproduction and fix plan.\n"
            "Provide an honest review. Flag any missing stack traces, weak reproduction scripts, or low confidence fix plans as 'issues_found'. Provide 'improvements'.\n"
            "Set 'final_validation' to 'PASS' or 'FAIL'.\n\n"
            "Reproduction Status: {status}\n"
            "Confidence: {confidence}\n"
            "Patch Strategy: {strategy}\n"
        )

    def run(self, triage_output: TriageOutput, log_output: LogAnalysisOutput, repro_output: ReproductionOutput, fix_output: FixPlannerOutput) -> CriticOutput:
        chain = self.prompt | self.llm
        return chain.invoke({
            "status": repro_output.status,
            "confidence": fix_output.confidence,
            "strategy": fix_output.patch_strategy,
        })
