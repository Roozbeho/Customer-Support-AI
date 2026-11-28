"""Evaluate line coverage thresholds from the combined coverage report."""

import json
import sys
from pathlib import Path

GROUPS = {
    "auth": ("auth.py", "identity.py"),
    "routing": ("pipeline.py", "ticket_effects.py", "reviews.py"),
    "workflow state": ("workflow.py", "jobs.py"),
    "idempotency": ("registration.py", "runs.py", "support_commands.py"),
    "outbox": ("broker.py", "publisher.py", "events.py"),
}


def gate(report):
    files = {Path(name).name: entry["summary"] for name, entry in report["files"].items()}

    def check(label, entries, minimum):
        total = sum(stats["num_statements"] for stats in entries)
        ran = sum(stats["covered_lines"] for stats in entries)
        branches = sum(stats["num_branches"] for stats in entries)
        branch_ran = sum(stats["covered_branches"] for stats in entries)
        percentage = 100 * ran / total if total > 0 else 0
        branch_percentage = 100 * branch_ran / branches if branches > 0 else 100
        print(
            f"{label}: {ran}/{total} lines ({percentage:.2f}%, min {minimum}%), "
            f"{branch_ran}/{branches} branches ({branch_percentage:.2f}%)",
        )
        return percentage >= minimum

    results = [check("application", [row["summary"] for row in report["files"].values()], 85)]
    for label, names in GROUPS.items():
        results.append(check(label, [files[name] for name in names], 90))
    return all(results)


if __name__ == "__main__":
    sys.exit(0 if gate(json.loads(Path(sys.argv[1]).read_text())) else 1)
