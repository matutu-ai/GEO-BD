"""Check user-facing CLI boundaries in a fresh Python process."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests/fixtures/sample_company.json"
NOTICE = "LEGACY / 非 Standard"
ENTRIES = (
    "../main.py", "main.py", "scripts/run_diagnostic.py", "scripts/run_diagnosis.py",
    "scripts/run_geo_bd_diagnostic.py", "scripts/generate_precheck.py", "scripts/build_ai_learning_pack.py",
)


def run_cli(entry: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / entry), *args],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30,
    )


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("flags", [(), ("--legacy-a",)])
def test_refuse_before_read_or_write(entry, flags, tmp_path):
    result = run_cli(entry, *flags, "--input", str(tmp_path / "missing.json"),
                     "--output", str(tmp_path / "report"))
    assert result.returncode == 2
    assert "--legacy-ack" in result.stderr
    assert "run_initial_diagnostic.py" in result.stderr
    assert not result.stdout
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("entry", ENTRIES)
def test_mark_legacy_exports(entry, tmp_path):
    args = ["--legacy-ack", "--input", str(SAMPLE)]
    if entry.endswith("main.py"):
        args.extend(["--output", str(tmp_path)])
    elif entry.endswith("generate_precheck.py"):
        args = ["--legacy-ack", "--company", "示例公司", "--output", str(tmp_path / "report.md")]
    elif entry.endswith("build_ai_learning_pack.py"):
        source = tmp_path / "source.json"
        initial = run_cli("scripts/run_diagnostic.py", *args, "--offline", "--json", str(source))
        assert initial.returncode == 0, initial.stderr
        args = ["--legacy-ack", "--input", str(source), "--output", str(tmp_path / "report.md"),
                "--json", str(tmp_path / "report.json")]
    else:
        args.extend(["--offline", "--output", str(tmp_path / "report.md"),
                     "--json", str(tmp_path / "report.json")])
    result = run_cli(entry, *args)
    assert result.returncode == 0, result.stderr
    if not entry.endswith("generate_precheck.py"):
        assert NOTICE in result.stdout.splitlines()[0]
    assert list(tmp_path.glob("*.md"))
    for path in tmp_path.iterdir():
        content = path.read_text(encoding="utf-8")
        if path.suffix == ".json":
            data = json.loads(content)
            assert next(iter(data.items())) == ("legacy_notice", NOTICE), path.name
        else:
            assert NOTICE in content.splitlines()[0], path.name


def test_standard_is_default_for_readme_and_stays_unmarked(tmp_path):
    readme = (ROOT.parent / "README.md").read_text(encoding="utf-8")
    first_shell = readme.split("```bash", 1)[1].split("```", 1)[0]
    assert "scripts/run_initial_diagnostic.py" in first_shell
    assert "run_diagnostic.py" not in first_shell
    report = tmp_path / "standard.md"
    contract = tmp_path / "standard.json"
    result = run_cli("scripts/run_initial_diagnostic.py", "--offline", "--input", str(SAMPLE),
                     "--output", str(report), "--json", str(contract))
    assert result.returncode == 0, result.stderr
    assert NOTICE not in report.read_text(encoding="utf-8")
    data = json.loads(contract.read_text(encoding="utf-8"))
    assert "legacy_notice" not in data
    assert "report_projection" in data
