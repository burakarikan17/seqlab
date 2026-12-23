"""Teslim sözleşmesi testleri.

Ödev, otomatik bir değerlendirme hattı tarafından okunacağı için dizin
yapısı ve SUBMISSION.json biçimi bağlayıcıdır. Bu testler o sözleşmenin
bozulmadığını her commit'te doğrular.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "README.md",
    "AGENTS.md",
    "SUBMISSION.json",
    ".env.example",
    ".gitignore",
    ".github/workflows/ci.yml",
    "docs/01_PRD.md",
    "docs/02_ARCHITECTURE.md",
    "docs/03_AI_WORKFLOW.md",
    "docs/04_TEST_REPORT.md",
]

REQUIRED_DIRECTORIES = ["docs", "src", "tests", ".github/workflows"]

SUBMISSION_REQUIRED_KEYS = [
    "project_name",
    "live_url",
    "health_endpoint",
    "repo_url",
    "ci_run_url",
    "demo_video_url",
    "demo_timestamps",
    "tech_stack",
    "ai_tools_used",
    "team_members",
]

TIMESTAMP_KEYS = [
    "live_product_walkthrough",
    "core_logic_and_error_case",
    "ci_cd_and_ai_workflow",
]

MEMBER_KEYS = ["name", "student_id", "github_username", "role"]


@pytest.mark.parametrize("relative_path", REQUIRED_FILES)
def test_zorunlu_dosya_mevcut(relative_path: str) -> None:
    """Ödevde adı geçen zorunlu dosyalar yerinde olmalıdır."""
    path = PROJECT_ROOT / relative_path
    assert path.is_file(), f"Zorunlu dosya eksik: {relative_path}"
    assert path.stat().st_size > 0, f"Zorunlu dosya boş: {relative_path}"


@pytest.mark.parametrize("relative_path", REQUIRED_DIRECTORIES)
def test_zorunlu_dizin_mevcut(relative_path: str) -> None:
    """Zorunlu dizin yapısı korunmalıdır."""
    assert (PROJECT_ROOT / relative_path).is_dir(), f"Zorunlu dizin eksik: {relative_path}"


def _load_submission() -> dict:
    return json.loads((PROJECT_ROOT / "SUBMISSION.json").read_text(encoding="utf-8"))


def test_submission_gecerli_json() -> None:
    """SUBMISSION.json ayrıştırılabilir bir JSON nesnesi olmalıdır."""
    assert isinstance(_load_submission(), dict)


@pytest.mark.parametrize("key", SUBMISSION_REQUIRED_KEYS)
def test_submission_zorunlu_alanlar(key: str) -> None:
    """Değerlendirme hattının okuduğu alanların tamamı bulunmalıdır."""
    assert key in _load_submission(), f"SUBMISSION.json içinde eksik alan: {key}"


@pytest.mark.parametrize("key", TIMESTAMP_KEYS)
def test_submission_demo_zaman_damgalari(key: str) -> None:
    """Demo videosunun üç bölümü için zaman damgası tanımlı olmalıdır."""
    assert key in _load_submission()["demo_timestamps"], f"Eksik zaman damgası: {key}"


def test_submission_ekip_uyeleri() -> None:
    """Her ekip üyesi için dört alan da dolu olmalıdır."""
    members = _load_submission()["team_members"]
    assert isinstance(members, list) and members, "team_members boş olamaz"
    for index, member in enumerate(members):
        for key in MEMBER_KEYS:
            assert key in member, f"{index}. üyede eksik alan: {key}"
            assert str(member[key]).strip(), f"{index}. üyede boş alan: {key}"


def test_submission_localhost_icermiyor() -> None:
    """Canlı URL alanları localhost olamaz (ödev şartı)."""
    submission = _load_submission()
    for field in ("live_url", "health_endpoint"):
        value = str(submission[field]).lower()
        assert "localhost" not in value, f"{field} localhost olamaz"
        assert "127.0.0.1" not in value, f"{field} 127.0.0.1 olamaz"


def test_env_dosyasi_commitlenmemis() -> None:
    """Gerçek .env dosyası repoda bulunmamalıdır."""
    assert not (PROJECT_ROOT / ".env").exists(), ".env dosyası repoda olmamalı"


def test_gitignore_env_disliyor() -> None:
    """.gitignore, .env dosyasını dışlamalıdır."""
    content = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in content, ".gitignore içinde .env kuralı yok"
