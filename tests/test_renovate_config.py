"""The acceptance criteria of ONN-27 ("renovate.json for OnnoH/toolbox"), as tests.

AC-1  The repo has a `renovate.json` at the root, matching the config the issue
      specifies: the Renovate schema, `config:recommended`, the weekly window
      and one package rule that groups the GitHub Actions updates (ONN-627).
AC-2  `npx --package renovate renovate-config-validator renovate.json` exits 0.
      The same command runs in all seven OnnoH repos (ONN-627 AC-6).
AC-3  The checks that cover AC-1 and AC-2 run on every pull request, so "checks
      green" is a statement about these criteria and not only about ONN-8's.
AC-4  A change to the Renovate config leaves `.github/` alone: the board owns
      that directory as code owner.

ONN-627 rewrote the config to make Renovate quieter; its criteria are tested
below under their own numbers:

ONN-627 AC-1  Every GitHub Actions update comes as one pull request, majors
              included.
ONN-627 AC-2  Renovate opens pull requests once a week, read in
              Europe/Amsterdam; a security update does not wait for that.
ONN-627 AC-3  The Dependency Dashboard is off, so Renovate files no issue.
ONN-627 AC-4  Automerge appears nowhere: the ruleset on main wants QA's
              approval, so Renovate could never merge anything itself.

Like the ONN-8 tests, the AC-2 tests come in a pair: one validates the config
in the repo, one validates a config with a planted mistake, so that a validator
that passes everything cannot make AC-2 look satisfied. Without npx they skip
rather than pass.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
CONFIG = REPO / "renovate.json"
WORKFLOW = REPO / ".github" / "workflows" / "checks.yml"

# The config ONN-27 asks for as ONN-627 rewrote it, as the issues write it.
EXPECTED = {
    "$schema": "https://docs.renovatebot.com/renovate-schema.json",
    "extends": ["config:recommended"],
    "timezone": "Europe/Amsterdam",
    "schedule": ["before 6am on monday"],
    "dependencyDashboard": False,
    "vulnerabilityAlerts": {
        "description": "A security update does not wait for the weekly window.",
        "schedule": ["at any time"],
    },
    "packageRules": [
        {
            "description": (
                "Every GitHub Actions update in one pull request, majors included."
            ),
            "matchManagers": ["github-actions"],
            "groupName": "github-actions",
            "separateMajorMinor": False,
        }
    ],
}

# Running the validator fetches the renovate package on the first call.
VALIDATOR_TIMEOUT = 900


def run_validator(*args, cwd):
    return subprocess.run(
        ["npx", "--yes", "--package", "renovate", "renovate-config-validator", *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd,
        timeout=VALIDATOR_TIMEOUT,
    )


# --------------------------------------------------------------------------
# AC-1: renovate.json at the root, as specified
# --------------------------------------------------------------------------


def test_ac1_config_is_at_the_repo_root():
    assert CONFIG.is_file(), "AC-1: no renovate.json at the root of the repo"


def test_ac1_config_matches_the_specified_config():
    assert json.loads(CONFIG.read_text(encoding="utf-8")) == EXPECTED


# --------------------------------------------------------------------------
# ONN-627 AC-1: every GitHub Actions update in one pull request
# --------------------------------------------------------------------------


def actions_rules():
    rules = json.loads(CONFIG.read_text(encoding="utf-8"))["packageRules"]
    return [rule for rule in rules if rule.get("matchManagers") == ["github-actions"]]


def test_onn627_ac1_one_rule_groups_the_github_actions_updates():
    rules = actions_rules()
    assert len(rules) == 1, (
        "ONN-627 AC-1: expected exactly one rule for the github-actions manager"
    )
    assert rules[0].get("groupName"), (
        "ONN-627 AC-1: without a groupName every update gets its own pull request"
    )


def test_onn627_ac1_majors_ride_along_in_the_same_pull_request():
    assert actions_rules()[0].get("separateMajorMinor") is False, (
        "ONN-627 AC-1: without separateMajorMinor false a major splits off into "
        "a pull request of its own"
    )


# --------------------------------------------------------------------------
# ONN-627 AC-2, AC-3, AC-4: weekly, no dashboard, no automerge
# --------------------------------------------------------------------------


def test_onn627_ac2_pull_requests_come_in_a_weekly_window():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    assert config.get("schedule"), "ONN-627 AC-2: no schedule, so PRs come at any time"
    assert config.get("timezone") == "Europe/Amsterdam", (
        "ONN-627 AC-2: the window is read in the board's timezone"
    )


def test_onn627_ac2_security_updates_do_not_wait_for_the_window():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    assert config.get("vulnerabilityAlerts", {}).get("schedule") == ["at any time"], (
        "ONN-627 AC-2: a vulnerability fix may not wait for monday"
    )


def test_onn627_ac3_the_dependency_dashboard_is_off():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    assert config.get("dependencyDashboard") is False, (
        "ONN-627 AC-3: Renovate would keep a Dependency Dashboard issue open"
    )


def test_onn627_ac4_nothing_automerges():
    # Read as text: the rule is removed, not set to false, so the word may not
    # be in the file at all. The ruleset on main wants QA's approval, so
    # Renovate could never merge anything itself.
    assert "automerge" not in CONFIG.read_text(encoding="utf-8").lower(), (
        "ONN-627 AC-4: renovate.json still mentions automerge"
    )


# --------------------------------------------------------------------------
# AC-2: the config validator exits 0
# --------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("npx") is None, reason="no npx")
def test_ac2_validator_accepts_the_config():
    result = run_validator("renovate.json", cwd=REPO)
    assert result.returncode == 0, (
        f"AC-2: the validator rejected renovate.json:\n{result.stdout}{result.stderr}"
    )


@pytest.mark.skipif(shutil.which("npx") is None, reason="no npx")
def test_ac2_validator_rejects_a_config_with_a_mistake(tmp_path):
    """A validator that passes anything would make AC-2 meaningless."""
    broken = {"extends": ["config:recommended"], "packageRules": [{"automrge": True}]}
    (tmp_path / "renovate.json").write_text(json.dumps(broken), encoding="utf-8")
    result = run_validator("renovate.json", cwd=tmp_path)
    assert result.returncode != 0, "AC-2: the validator passed a misspelled option"


# --------------------------------------------------------------------------
# AC-3: these criteria are checked on every pull request
# --------------------------------------------------------------------------


@pytest.fixture(scope="module")
def workflow():
    with WORKFLOW.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def test_ac3_a_job_discovers_the_whole_tests_folder(workflow):
    """This file has to be picked up without naming it in the workflow."""
    runs = [
        str(step.get("run", ""))
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
    ]
    discovering = [run for run in runs if "pytest tests " in f"{run} "]
    assert discovering, "AC-3: no job runs pytest over the tests folder"
    assert not any(Path(__file__).name in run for run in runs), (
        "AC-3: the gate names this file instead of discovering it"
    )


def test_ac3_the_checks_run_on_pull_requests(workflow):
    # PyYAML reads an unquoted `on:` key as the boolean True.
    on = workflow.get("on", workflow.get(True))
    assert "pull_request" in on, "AC-3: the checks do not run on pull requests"


def test_ac3_this_file_is_not_excluded_from_the_run(workflow):
    ignored = [
        part
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
        for part in str(step.get("run", "")).split()
        if part.startswith("--ignore")
    ]
    assert not any(Path(__file__).name in part for part in ignored), (
        f"AC-3: this file is ignored by the gate: {ignored}"
    )


# --------------------------------------------------------------------------
# AC-4: a Renovate change leaves .github/ alone
# --------------------------------------------------------------------------


def git(*args):
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=False, cwd=REPO
    )


def changed_against_main():
    """The paths this working tree changes relative to origin/main, or None.

    None when the base commit is not in the clone (a shallow checkout that
    cannot reach it): a missing base is a reason to skip, not to pass.
    """
    if git("rev-parse", "--verify", "--quiet", "origin/main").returncode != 0:
        if git("fetch", "--no-tags", "--depth=1", "origin", "main").returncode != 0:
            return None
        base = "FETCH_HEAD"
    else:
        base = "origin/main"
    merge_base = git("merge-base", base, "HEAD")
    if merge_base.returncode == 0:
        base = merge_base.stdout.strip()
    diff = git("diff", "--name-only", base, "HEAD")
    if diff.returncode != 0:
        return None
    return [line for line in diff.stdout.splitlines() if line]


def test_ac4_a_renovate_change_touches_nothing_under_github():
    changed = changed_against_main()
    if changed is None:
        pytest.skip("origin/main is not reachable from this checkout")
    if "renovate.json" not in changed:
        pytest.skip("this change does not touch renovate.json")
    offending = [path for path in changed if path.startswith(".github/")]
    assert not offending, (
        f"AC-4: the board owns .github/ as code owner; drop {offending} "
        "from this change and put it in its own pull request"
    )
