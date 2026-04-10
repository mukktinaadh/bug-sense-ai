"""Tooling layer for BugSense AI."""

import re
import subprocess
from pathlib import Path
from typing import Optional


class LogSearchTool:
    """Search logs using grep/ripgrep patterns."""

    def search(
        self,
        pattern: str,
        log_content: str,
        use_regex: bool = True,
    ) -> list[str]:
        """Search for pattern in log content."""
        if use_regex:
            try:
                regex = re.compile(pattern, re.MULTILINE)
                return regex.findall(log_content)
            except re.error:
                pass
        return [line for line in log_content.split("\n") if pattern in line]

    def extract_error_lines(self, log_content: str) -> list[str]:
        """Extract lines containing error indicators."""
        error_patterns = [
            r"ERROR",
            r"Exception",
            r"Traceback",
            r"FAILED",
            r"CRITICAL",
        ]
        results = []
        for line in log_content.split("\n"):
            for pattern in error_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    results.append(line.strip())
                    break
        return results


class StackTraceParser:
    """Parse stack traces from logs."""

    def extract_stack_traces(self, log_content: str) -> list[str]:
        """Extract all stack traces from log content."""
        stack_traces = []
        current_trace = []
        in_trace = False

        for line in log_content.split("\n"):
            if "Traceback" in line or line.startswith("  File "):
                in_trace = True
                current_trace.append(line)
            elif in_trace:
                if line.strip() == "":
                    if current_trace:
                        stack_traces.append("\n".join(current_trace))
                        current_trace = []
                    in_trace = False
                else:
                    current_trace.append(line)

        if current_trace:
            stack_traces.append("\n".join(current_trace))

        return stack_traces

    def parse_trace(self, trace: str) -> dict:
        """Parse a single stack trace into structured data."""
        lines = trace.strip().split("\n")
        frames = []
        error_msg = ""

        for i, line in enumerate(lines):
            if line.startswith("  File "):
                match = re.match(r'  File "([^"]+)", line (\d+), in (.+)', line)
                if match:
                    frames.append(
                        {
                            "file": match.group(1),
                            "line": int(match.group(2)),
                            "function": match.group(3),
                        }
                    )
            elif i == 0 and "Error" in line:
                error_msg = line.strip()

        return {"error": error_msg, "frames": frames}


class ExecutionTool:
    """Execute commands and capture output."""

    def run(
        self,
        command: str,
        cwd: Optional[str] = None,
        timeout: int = 30,
    ) -> tuple[int, str, str]:
        """Run a command and return (returncode, stdout, stderr)."""
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", f"Command timed out after {timeout} seconds"
        except Exception as e:
            return -1, "", str(e)

    def run_pytest(self, test_file: str) -> tuple[int, str, str]:
        """Run a pytest test file."""
        return self.run(f"pytest {test_file} -v")

    def run_python(self, script: str) -> tuple[int, str, str]:
        """Run a Python script."""
        return self.run(f"python {script}")


class CodeGenerator:
    """Generate reproduction code."""

    def generate_repro_script(
        self,
        bug_info: dict,
        trace_info: Optional[dict] = None,
    ) -> str:
        """Generate a minimal reproduction script."""
        symptoms = bug_info.get("symptoms", "")
        actual = bug_info.get("actual", "")

        frames = trace_info.get("frames", []) if trace_info else []

        script_lines = [
            "#!/usr/bin/env python3",
            '"""Auto-generated reproduction script."""',
            "",
            "import sys",
        ]

        if frames and any("requests" in f.get("file", "") for f in frames):
            script_lines.append("import requests")

        script_lines.extend(
            [
                "",
                "def reproduce():",
                f'    """Reproduce: {actual[:80]}..."""',
                "    pass",
                "",
            ]
        )

        script_lines.extend(
            [
                "if __name__ == '__main__':",
                "    try:",
                "        reproduce()",
                "    except Exception as e:",
                "        print(f'REPRODUCTION FAILED: {e}', file=sys.stderr)",
                "        sys.exit(1)",
                "",
                "    print('REPRODUCTION SUCCEEDED - No error raised', file=sys.stderr)",
                "    sys.exit(1)",
            ]
        )

        return "\n".join(script_lines)
