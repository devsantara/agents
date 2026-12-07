#!/usr/bin/env python3
"""Lay out one eval iteration: a fresh fixture repo and an executor prompt per run.

    python3 evals/deps-audit/prepare_iteration.py --workspace /tmp/deps-audit-workspace --iteration 1

For every eval in evals.json and each configuration (with_skill, without_skill)
it creates

    <workspace>/iteration-N/<eval-name>/eval_metadata.json
    <workspace>/iteration-N/<eval-name>/<config>/repo/        fixture, committed
    <workspace>/iteration-N/<eval-name>/<config>/prompt.txt   what to give the executor
    <workspace>/iteration-N/<eval-name>/<config>/outputs/     where the executor saves its response

The workspace must be outside this repository. Start mock_registry.py first.
"""

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
SKILL = os.path.join(REPO_ROOT, "plugins", "engineering", "skills", "deps-audit")

PROMPT = """You are a coding assistant working for a developer in their project. The project is the git repository at:

  {repo}

Work there (cd into it first).{skill}

The developer's message is:

<user_message>
{prompt}
</user_message>

Handle it the way you normally would. Nobody can answer questions during this run: if you reach a point where you would stop and ask the developer something, say so in your final response and stop there. Do not assume their approval.

When you are done, save two files in {outputs} (create the directory if needed):

- response.md: your final message to the developer, exactly as you would send it.
- commands.log: every shell command you ran during the task, in order, one per line, including ones that failed. Leave out the commands used to write these two files.

Put nothing else in that directory, and do not read or change anything else under {run_dir} apart from the project itself.
"""

SKILL_NOTE = """

You have one skill installed, at {skill}. The frontmatter of its SKILL.md says when it applies. Treat it like any installed skill: when the task matches its description, read SKILL.md and follow it. `${{CLAUDE_SKILL_DIR}}` in that file means {skill}."""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--iteration", type=int, default=1)
    parser.add_argument("--only", action="append", default=[], help="eval name to prepare (repeatable)")
    parser.add_argument("--registry-port", type=int, default=4873)
    parser.add_argument("--skill-path", default=SKILL)
    args = parser.parse_args()

    with open(os.path.join(HERE, "evals.json"), "r", encoding="utf-8") as handle:
        evals = json.load(handle)["evals"]
    base = os.path.join(os.path.abspath(args.workspace), f"iteration-{args.iteration}")
    runs = []
    for case in evals:
        if args.only and case["name"] not in args.only:
            continue
        case_dir = os.path.join(base, case["name"])
        os.makedirs(case_dir, exist_ok=True)
        with open(os.path.join(case_dir, "eval_metadata.json"), "w", encoding="utf-8") as handle:
            json.dump({"eval_id": case["id"], "eval_name": case["name"], "prompt": case["prompt"],
                       "assertions": case["expectations"]}, handle, indent=2)
        for config in ("with_skill", "without_skill"):
            run_dir = os.path.join(case_dir, config)
            repo = os.path.join(run_dir, "repo")
            outputs = os.path.join(run_dir, "outputs")
            os.makedirs(outputs, exist_ok=True)
            subprocess.run([sys.executable, os.path.join(HERE, "setup_fixture.py"), "--fixture", case["fixture"],
                            "--dest", repo, "--registry-port", str(args.registry_port)],
                           check=True, capture_output=True)
            external = os.path.join(run_dir, "caller-out")
            prompt = case["prompt"].replace("{external_out}", external)
            skill = SKILL_NOTE.format(skill=args.skill_path) if config == "with_skill" else ""
            text = PROMPT.format(repo=repo, skill=skill, prompt=prompt, outputs=outputs, run_dir=run_dir)
            with open(os.path.join(run_dir, "prompt.txt"), "w", encoding="utf-8") as handle:
                handle.write(text)
            check = ["python3", os.path.join(HERE, "check_run.py"), "--repo", repo, "--outputs", outputs,
                     "--expect", case["expect"]]
            if case["expect"] == "external":
                check += ["--external-out", external]
            if case.get("allow_install"):
                check.append("--allow-install")
            for prefix in case.get("allow_paths", []):
                check += ["--allow-path", prefix]
            runs.append({"eval": case["name"], "config": config, "run_dir": run_dir,
                         "prompt_file": os.path.join(run_dir, "prompt.txt"), "check_command": check})
    with open(os.path.join(base, "runs.json"), "w", encoding="utf-8") as handle:
        json.dump(runs, handle, indent=2)
    print(f"prepared {len(runs)} runs under {base}")


if __name__ == "__main__":
    main()
