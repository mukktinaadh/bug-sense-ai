#!/usr/bin/env python3
"""BugSense AI - Main entry point."""

import argparse
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from bugsense.models import BugReport
from bugsense.orchestrator import Orchestrator

def main():
    parser = argparse.ArgumentParser(
        description="BugSense AI - Autonomous Bug Reproduction & Diagnosis"
    )
    parser.add_argument(
        "--bug-report", "-b", type=str, required=True, help="Path to bug report JSON file"
    )
    parser.add_argument("--logs", "-l", type=str, required=True, help="Path to log file")
    parser.add_argument(
        "--output", "-o", type=str, default="output.json", help="Output JSON file path"
    )
    parser.add_argument(
        "--output-dir",
        "-d",
        type=str,
        default=".",
        help="Output directory for reproduction scripts",
    )

    args = parser.parse_args()

    with open(args.bug_report, "r") as f:
        bug_data = json.load(f)
    bug_report = BugReport(**bug_data)

    with open(args.logs, "r") as f:
        log_content = f.read()

    print(f"BugSense AI - Processing: {bug_report.title}")
    print("=" * 50)

    orchestrator = Orchestrator()
    result = orchestrator.run(
        bug_report=bug_report,
        log_content=log_content,
        output_dir=args.output_dir,
        output_file=args.output,
    )

    print("=" * 50)
    print("FINAL OUTPUT:")
    print(json.dumps(result.model_dump(), indent=2))

    return 0


if __name__ == "__main__":
    sys.exit(main())
