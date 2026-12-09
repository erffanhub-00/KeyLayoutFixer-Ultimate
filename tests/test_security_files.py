"""Static checks for the supply-chain / repo hardening files."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


def test_ci_workflow_is_read_only():
    ci = _read(".github/workflows/ci.yml")
    assert "permissions:\n  contents: read" in ci
    assert "contents: write" not in ci
    assert "persist-credentials: false" in ci


def test_release_write_only_on_release_job():
    release = _read(".github/workflows/release.yml")
    # Top level is read-only; the single write grant belongs to the
    # release job (after its job header).
    assert "permissions:\n  contents: read" in release
    assert release.count("contents: write") == 1
    assert release.index("contents: write") > release.index("release:\n")
    assert release.count("persist-credentials: false") == 2


def test_release_checksums_and_tag_version_check():
    release = _read(".github/workflows/release.yml")
    assert "SHA256SUMS.txt" in release
    assert "sha256sum -c SHA256SUMS.txt" in release
    assert "GITHUB_REF_NAME" in release
    assert "__version__" in release


def test_security_policy_and_dependabot_exist():
    security = _read("SECURITY.md")
    assert "security/advisories" in security
    assert "plaintext" in security
    dependabot = _read(".github/dependabot.yml")
    assert 'package-ecosystem: "pip"' in dependabot
    assert 'package-ecosystem: "github-actions"' in dependabot


def test_gitignore_covers_secrets_and_local_data():
    gitignore = _read(".gitignore")
    for pattern in (".env", "!.env.example", "*.pem", "*.key", "id_rsa*",
                    "history.json", "config.json"):
        assert pattern in gitignore
