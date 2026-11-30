"""Contract tests for the serial-drama pipeline (series layer for micro-drama).

These lock the structural promises the skills make: stage order and data flow,
approval gates on every stage that spends money, artifact schemas that actually
validate, and the binding rules (pilot first, runtime routing, no silent
substitution) that the director skills state in prose.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from lib.checkpoint import get_pipeline_stages
from lib.pipeline_loader import load_pipeline
from schemas.artifacts import ARTIFACT_NAMES, load_schema, validate_artifact

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"
PIPELINE = "serial-drama"

EXPECTED_STAGES = [
    "idea",
    "series_plan",
    "episode_plan",
    "screenplay",
    "continuity",
    "shot_design",
    "pilot",
    "assets",
    "shot_qc",
    "audio",
    "edit",
    "compose",
    "series_review",
    "publish",
]

NEW_ARTIFACTS = [
    "series_bible",
    "episode_plan",
    "continuity_ledger",
    "beat_map",
    "shot_table",
    "drama_qc_report",
    "production_state",
    "voice_bank",
]

SAMPLES = {
    "series_bible": {
        "version": "1.0",
        "title": "Sample Series",
        "premise": "A contract breaks and neither side can leave.",
        "engine": "Each episode forces one new concession.",
        "format": {"aspect_ratio": "9:16", "episode_seconds": {"min": 60, "max": 180}, "language": "ko"},
        "rhythm_profile": {"status": "proposed", "provenance": "starting point, unmeasured"},
        "unit_chain": [
            {"unit_id": "U1", "episode_range": {"start": 1, "end": 10}, "conflict": "the contract", "closing_payoff": "the exit"}
        ],
        "cast": [{"character_id": "C1", "name": "Seo-ha", "tier": "lead"}],
    },
    "episode_plan": {
        "version": "1.0",
        "series_ref": "Sample Series",
        "episodes": [
            {
                "episode_id": "EP001",
                "unit_id": "U1",
                "target_seconds": 90,
                "entry_state": "bound by contract",
                "exit_state": "the secret is out",
                "hook": {"type": "suspense", "description": "a phone rings at the wedding"},
                "conflict_signature": {"pressure_pattern": "exposure", "resolution_pattern": "bluff"},
            }
        ],
    },
    "continuity_ledger": {
        "version": "1.0",
        "series_ref": "Sample Series",
        "characters": [{"character_id": "C1", "identity_string": "woman, 29, ...", "alive": True}],
        "locks": [{"lock_id": "L1", "entity_ref": "C1", "phrase": "mole under the left eye"}],
    },
    "beat_map": {
        "version": "1.0",
        "series_ref": "Sample Series",
        "episodes": [
            {
                "episode_id": "EP001",
                "target_seconds": 90,
                "beats": [{"beat_id": "B1", "kind": "cold_open", "start_seconds": 0, "end_seconds": 5}],
            }
        ],
    },
    "shot_table": {
        "version": "1.0",
        "series_ref": "Sample Series",
        "shots": [
            {
                "shot_id": "SHOT-EP001-001",
                "episode_id": "EP001",
                "duration_seconds": 4,
                "camera": {"size": "close-up", "movement": "static"},
                "action": "she looks up from the phone",
                "lock_line": "same light, same facing, camera left",
                "readiness": {"ready": False, "blockers": ["no reference sheet"]},
            }
        ],
    },
    "drama_qc_report": {
        "version": "1.0",
        "scope": "pilot",
        "subject_id": "SHOT-EP001-001",
        "verdict": "PROVISIONAL",
        "findings": [],
    },
    "production_state": {"version": "1.0", "series_ref": "Sample Series", "artifacts": []},
    "voice_bank": {
        "version": "1.0",
        "series_ref": "Sample Series",
        "voices": [{"character_id": "C1", "engine": "qwen3_tts_local", "status": "draft"}],
    },
}


@pytest.fixture(scope="module")
def manifest() -> dict:
    return load_pipeline(PIPELINE)


def test_stage_order_is_the_declared_one() -> None:
    assert get_pipeline_stages(PIPELINE) == EXPECTED_STAGES


def test_every_stage_and_required_skill_exists(manifest: dict) -> None:
    refs = {stage["skill"] for stage in manifest["stages"]} | set(manifest["required_skills"])
    refs.add(manifest["orchestration"]["skill"])
    for ref in refs:
        assert (SKILLS / f"{ref}.md").is_file(), f"missing skill file for {ref}"


def test_every_stage_skill_is_listed_in_required_skills(manifest: dict) -> None:
    required = set(manifest["required_skills"])
    for stage in manifest["stages"]:
        assert stage["skill"] in required, f"{stage['skill']} not in required_skills"


@pytest.mark.parametrize("name", NEW_ARTIFACTS)
def test_new_artifact_is_registered_and_validates(name: str) -> None:
    assert name in ARTIFACT_NAMES
    assert "$schema" in load_schema(name)
    validate_artifact(name, SAMPLES[name])


def test_every_produced_artifact_has_a_schema(manifest: dict) -> None:
    for stage in manifest["stages"]:
        for artifact in stage.get("produces", []):
            assert artifact in ARTIFACT_NAMES, f"{stage['name']} produces unregistered {artifact}"


def test_required_inputs_are_produced_by_earlier_stages(manifest: dict) -> None:
    produced: set[str] = set()
    for stage in manifest["stages"]:
        for needed in stage.get("required_artifacts_in", []):
            assert needed in produced, f"{stage['name']} needs {needed} before any stage produced it"
        produced.update(stage.get("produces", []))


def test_stages_that_spend_money_are_gated(manifest: dict) -> None:
    gated = {s["name"]: s.get("human_approval_default") for s in manifest["stages"]}
    for name in ("idea", "series_plan", "episode_plan", "shot_design", "pilot", "assets", "audio", "publish"):
        assert gated[name] is True, f"{name} must require human approval"


def test_pilot_stage_blocks_the_batch(manifest: dict) -> None:
    stages = {s["name"]: s for s in manifest["stages"]}
    assert "production_state" in stages["pilot"]["produces"]
    assert "production_state" in stages["assets"]["required_artifacts_in"]
    criteria = " ".join(stages["pilot"]["success_criteria"])
    assert "pilot.status is approved" in criteria


def test_episode_id_pattern_is_enforced() -> None:
    bad = dict(SAMPLES["episode_plan"])
    bad["episodes"] = [dict(bad["episodes"][0], episode_id="EP1")]
    with pytest.raises(Exception):
        validate_artifact("episode_plan", bad)


def test_rhythm_profile_status_is_an_enum() -> None:
    bad = dict(SAMPLES["series_bible"])
    bad["rhythm_profile"] = {"status": "maybe"}
    with pytest.raises(Exception):
        validate_artifact("series_bible", bad)


def test_shot_table_requires_a_readiness_verdict() -> None:
    bad = dict(SAMPLES["shot_table"])
    shot = {k: v for k, v in bad["shots"][0].items() if k != "readiness"}
    bad["shots"] = [shot]
    with pytest.raises(Exception):
        validate_artifact("shot_table", bad)


def _read(skill: str) -> str:
    return (SKILLS / "pipelines" / PIPELINE / f"{skill}.md").read_text(encoding="utf-8")


def test_executive_producer_states_the_binding_spend_rules() -> None:
    body = _read("executive-producer")
    for phrase in ("Pilot first", "No silent substitution", "Announce before every paid call", "Stale propagation"):
        assert phrase in body, f"executive-producer lost the rule: {phrase}"


def test_compose_director_routes_by_the_approved_runtime() -> None:
    body = _read("compose-director")
    assert "render_runtime" in body
    assert "hyperframes_compose" in body
    assert "Never rewrite `render_runtime`" in body


CHECK_ID = re.compile(r"\b(?:(?:E|CON|SHOT)-[A-Z]+-\d{2}|(?:SPEND|STALE)-\d{2})\b")


def test_every_check_id_used_in_a_skill_is_defined_in_the_registry_table() -> None:
    defined = set(CHECK_ID.findall(_read("executive-producer")))
    assert defined, "check id table is empty"
    for path in (SKILLS / "pipelines" / PIPELINE).glob("*.md"):
        used = set(CHECK_ID.findall(path.read_text(encoding="utf-8")))
        assert used <= defined, f"{path.name} uses undefined check ids: {sorted(used - defined)}"


def test_skills_do_not_claim_tools_that_are_not_shipped() -> None:
    """v0.1 has no deterministic checkers, dialogue TTS or SFX generator; skills must say so."""
    assert "not available" in _read("audio-director")
    assert "Automation status (v0.1)" in _read("executive-producer")


def test_manifest_file_declares_the_expected_stages() -> None:
    raw = yaml.safe_load((ROOT / "pipeline_defs" / f"{PIPELINE}.yaml").read_text(encoding="utf-8"))
    assert [s["name"] for s in raw["stages"]] == EXPECTED_STAGES
