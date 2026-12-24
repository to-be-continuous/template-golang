#!/usr/bin/env python3
"""Render template-golang variants and verify 2-layer overlay and 3-layer inheritance."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_BASE = TEMPLATE_ROOT.parent / "template-base"

TEMPLATE_BASE_FILES = {
    ".agents/goal-template.md",
    ".agents/subagent-common.md",
    ".copier-answers.yml",
    ".githooks/pre-commit",
    ".githooks/pre-push",
    ".gitignore",
    ".worktreeinclude",
    "AGENTS.md",
    "agent-state/issues.json",
    "lefthook.yml",
    "scripts/new-worktree.sh",
    "scripts/verify.sh",
}


def clean_env_for_nix(cmd: list[str]) -> dict[str, str]:
    """Strip host Guix LD_LIBRARY_PATH when invoking Nix binaries to avoid glibc mismatch."""
    env = os.environ.copy()
    if cmd and cmd[0] == "nix" and "/gnu/store" in env.get("LD_LIBRARY_PATH", ""):
        env.pop("LD_LIBRARY_PATH", None)
    return env


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run a subprocess and raise with stdout/stderr on failure."""
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=clean_env_for_nix(cmd),
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}) in {cwd}: {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def is_dirty_repo(repo: Path) -> bool:
    """Return True if git repository has uncommitted or untracked changes."""
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    return bool(proc.stdout.strip())


def copier_copy(src: Path, dest: Path, data: dict[str, str], *, force: bool = True) -> None:
    """Copy a Copier template into dest with explicit answers."""
    cmd = ["copier", "copy", "--defaults"]
    if force:
        cmd.append("--force")
    if not is_dirty_repo(src):
        cmd.append("--vcs-ref=HEAD")
    for key, val in data.items():
        cmd.extend(["-d", f"{key}={val}"])
    cmd.extend([str(src), str(dest)])
    run(cmd, cwd=src)


def file_hashes(root: Path) -> dict[str, str]:
    """Return relative file paths mapped to their SHA-256 digests."""
    result: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and ".git" not in path.parts:
            rel = path.relative_to(root).as_posix()
            result[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def assert_common_layout(root: Path) -> None:
    """Verify files present in every template-golang variant."""
    required = [
        ".agents/stack-golang.md",
        ".copier-answers.golang.yml",
        ".envrc",
        ".gitignore.d/10-golang.ignore",
        ".golangci.yml",
        ".yamllint.yml",
        "LICENSE",
        "README.md",
        "flake.nix",
        "go.mod",
        "nix/parts/00-harness.nix",
        "nix/parts/10-golang.nix",
        "policy/golang.rego",
        "policy/semgrep-golang.yml",
        "scripts/check-coverage.sh",
        "scripts/check-nixf.sh",
        "scripts/verify-golang.sh",
        "scripts/verify.d/lint/.gitkeep",
        "scripts/verify.d/unit/.gitkeep",
        "scripts/verify.d/security/.gitkeep",
        "scripts/verify.d/deep/.gitkeep",
        "statix.toml",
    ]
    for rel in required:
        assert (root / rel).is_file(), f"Missing required file: {rel}"

    for exe in ("scripts/verify-golang.sh", "scripts/check-coverage.sh", "scripts/check-nixf.sh"):
        mode = (root / exe).stat().st_mode
        assert bool(mode & stat.S_IXUSR), f"Script must be executable: {exe}"

    golangci = (root / ".golangci.yml").read_text(encoding="utf-8")
    assert 'version: "2"' in golangci, ".golangci.yml must declare schema version 2"


def assert_no_base_collisions(root: Path) -> None:
    """Ensure template-golang alone generates zero files owned by template-base."""
    rendered = set(file_hashes(root))
    overlap = rendered & TEMPLATE_BASE_FILES
    assert not overlap, f"Collision with template-base files: {sorted(overlap)}"


def assert_github_ci(root: Path, *, expected: bool) -> None:
    """Verify presence or absence of GitHub Actions files."""
    if not expected:
        assert not (root / ".github").exists(), ".github/ must not exist"
        return
    for rel in [
        ".github/zizmor.yml",
        ".github/actions/setup-nix-golang/action.yml",
        ".github/workflows/ci-golang.yml",
        ".github/workflows/lint-golang.yml",
        ".github/workflows/unit-golang.yml",
        ".github/workflows/security-golang.yml",
        ".github/workflows/deep-golang.yml",
    ]:
        assert (root / rel).is_file(), f"Missing GitHub CI file: {rel}"


def assert_gitlab_ci(root: Path, *, expected: bool) -> None:
    """Verify presence or absence of GitLab CI files."""
    if not expected:
        assert not (root / ".gitlab-ci.yml").exists(), ".gitlab-ci.yml must not exist"
        assert not (root / ".gitlab").exists(), ".gitlab/ must not exist"
        return
    for rel in [
        ".gitlab-ci.yml",
        ".gitlab/ci/golang-base.yml",
        ".gitlab/ci/golang-lint.yml",
        ".gitlab/ci/golang-unit.yml",
        ".gitlab/ci/golang-security.yml",
        ".gitlab/ci/golang-deep.yml",
    ]:
        assert (root / rel).is_file(), f"Missing GitLab CI file: {rel}"


def init_git_and_lock_flake(target: Path, shared_flake_lock: Path | None = None) -> Path:
    """Initialize a Git repository and lock or copy flake.lock."""
    run(["git", "init", "-b", "main"], cwd=target)
    run(["git", "config", "user.name", "CI"], cwd=target)
    run(["git", "config", "user.email", "ci@example.invalid"], cwd=target)
    run(["git", "add", "."], cwd=target)
    if shared_flake_lock is not None and shared_flake_lock.is_file():
        shutil.copy2(shared_flake_lock, target / "flake.lock")
    else:
        run(["nix", "flake", "update"], cwd=target)
    run(["git", "add", "flake.lock"], cwd=target)
    run(["git", "commit", "-m", "chore: initial render"], cwd=target)
    return target / "flake.lock"


def apply_simulated_grpc_child(target: Path) -> None:
    """Drop simulated 3rd-layer template-grpc-golang files with zero base edits."""
    (target / "nix/parts/20-grpc.nix").write_text(
        """_: {
  perSystem = { pkgs, ... }: {
    harness = {
      packages = [ pkgs.protobuf ];

      env = {
        GRPC_CHILD_ENABLED = "1";
      };
    };
  };
}
""",
        encoding="utf-8",
    )

    hook_path = target / "scripts/verify.d/lint/50-grpc.sh"
    hook_path.write_text(
        """#!/usr/bin/env bash
set -euo pipefail

if [[ ${GRPC_CHILD_ENABLED:-} != "1" ]]; then
  echo "GRPC_CHILD_ENABLED env var missing from nix/parts/20-grpc.nix" >&2
  exit 1
fi
command -v protoc >/dev/null 2>&1
""",
        encoding="utf-8",
    )
    hook_path.chmod(0o755)

    (target / "policy/grpc.rego").write_text(
        """package main

import rego.v1

deny contains msg if {
\tsome mod in input.modules
\tmod.Path == "google.golang.org/grpc/insecure-legacy"
\tmsg := sprintf("Module '%s' is forbidden by gRPC policy.", [mod.Path])
}
""",
        encoding="utf-8",
    )

    (target / "policy/semgrep-grpc.yml").write_text(
        """rules:
  - id: grpc-no-with-insecure
    languages: [go]
    severity: ERROR
    message: Do not use deprecated grpc.WithInsecure(); configure TLS credentials explicitly.
    pattern: grpc.WithInsecure()
    paths:
      include:
        - "*.go"
      exclude:
        - "policy/"
""",
        encoding="utf-8",
    )

    (target / ".agents/stack-grpc.md").write_text(
        "# Stack Rules — gRPC Child Extension\n\n- Always generate protobuf stubs via Buf.\n",
        encoding="utf-8",
    )

    (target / ".gitignore.d/20-grpc.ignore").write_text(
        "# Managed gRPC child ignore rules\n*.pb.go.tmp\n.buf-cache/\n",
        encoding="utf-8",
    )


def verify_nix_gates(target: Path, label: str, *, run_deep: bool = True, check_hook: bool = False) -> None:
    """Run nix flake check and all verify-golang.sh gates inside nix develop."""
    run(["nix", "flake", "check"], cwd=target)

    lint_proc = run(
        ["nix", "develop", "--command", "./scripts/verify-golang.sh", "--lint"],
        cwd=target,
    )
    if check_hook:
        assert "PASS [hook:lint:50-grpc.sh]" in lint_proc.stdout, (
            f"Expected child hook PASS output in lint:\n{lint_proc.stdout}"
        )

    # Ensure golangci-lint v2 produces zero deprecation warnings.
    if list(target.rglob("*.go")):
        gcl_proc = run(["nix", "develop", "--command", "golangci-lint", "run"], cwd=target)
        combined = gcl_proc.stdout + gcl_proc.stderr
        assert "level=warning" not in combined, f"Unexpected golangci-lint warnings:\n{combined}"

    run(["nix", "develop", "--command", "./scripts/verify-golang.sh", "--unit"], cwd=target)
    run(["nix", "develop", "--command", "./scripts/verify-golang.sh", "--security"], cwd=target)

    if run_deep:
        run(["nix", "develop", "--command", "./scripts/verify-golang.sh", "--deep"], cwd=target)

    print(f"PASS [nix-gates-{label}]")


def main() -> int:
    """Render variants, test 2-layer overlay and 3-layer child inheritance, and run Nix gates."""
    with tempfile.TemporaryDirectory(prefix="template-golang-test-") as tmp:
        tmp_path = Path(tmp)

        # Variant 1: cli + ci_provider=both
        cli_dir = tmp_path / "demo-cli"
        copier_copy(
            TEMPLATE_ROOT,
            cli_dir,
            {
                "project_type": "cli",
                "project_name": "demo-cli",
                "module_path": "github.com/to-be-continuous/demo-cli",
                "ci_provider": "both",
                "binary_cache": "cachix",
            },
        )
        assert_common_layout(cli_dir)
        assert_no_base_collisions(cli_dir)
        assert_github_ci(cli_dir, expected=True)
        assert_gitlab_ci(cli_dir, expected=True)
        assert (cli_dir / "cmd/demo-cli/main.go").is_file()
        assert (cli_dir / "cmd/demo-cli/main_test.go").is_file()
        assert (cli_dir / "internal/core/core.go").is_file()
        assert (cli_dir / "internal/core/core_test.go").is_file()
        assert not (cli_dir / "core.go").exists()
        print("PASS [render-cli-both]")

        # Variant 2: library + ci_provider=none
        lib_dir = tmp_path / "demo-lib"
        copier_copy(
            TEMPLATE_ROOT,
            lib_dir,
            {
                "project_type": "library",
                "project_name": "demo-lib",
                "module_path": "github.com/to-be-continuous/demo-lib",
                "ci_provider": "none",
                "binary_cache": "none",
            },
        )
        assert_common_layout(lib_dir)
        assert_no_base_collisions(lib_dir)
        assert_github_ci(lib_dir, expected=False)
        assert_gitlab_ci(lib_dir, expected=False)
        assert (lib_dir / "core.go").is_file()
        assert (lib_dir / "core_test.go").is_file()
        assert "package demolib" in (lib_dir / "core.go").read_text(encoding="utf-8")
        assert not (lib_dir / "cmd").exists()
        assert not (lib_dir / "internal").exists()
        print("PASS [render-library-none]")

        # Variant 3: service + ci_provider=gitlab
        svc_dir = tmp_path / "demo-svc"
        copier_copy(
            TEMPLATE_ROOT,
            svc_dir,
            {
                "project_type": "service",
                "project_name": "demo-svc",
                "module_path": "github.com/to-be-continuous/demo-svc",
                "ci_provider": "gitlab",
                "binary_cache": "attic",
            },
        )
        assert_common_layout(svc_dir)
        assert_no_base_collisions(svc_dir)
        assert_github_ci(svc_dir, expected=False)
        assert_gitlab_ci(svc_dir, expected=True)
        assert (svc_dir / "cmd/demo-svc/main.go").is_file()
        assert (svc_dir / "cmd/demo-svc/main_test.go").is_file()
        assert (svc_dir / "internal/core/core.go").is_file()
        print("PASS [render-service-gitlab]")

        # Variant 4: include_starter_code=false
        empty_dir = tmp_path / "demo-empty"
        copier_copy(
            TEMPLATE_ROOT,
            empty_dir,
            {
                "project_type": "cli",
                "project_name": "demo-empty",
                "module_path": "github.com/to-be-continuous/demo-empty",
                "include_starter_code": "false",
                "ci_provider": "github",
                "binary_cache": "none",
            },
        )
        assert_common_layout(empty_dir)
        assert_no_base_collisions(empty_dir)
        assert_github_ci(empty_dir, expected=True)
        assert_gitlab_ci(empty_dir, expected=False)
        assert not (empty_dir / "cmd").exists()
        assert not (empty_dir / "internal").exists()
        assert not (empty_dir / "core.go").exists()
        assert not (empty_dir / "core_test.go").exists()
        print("PASS [render-no-starter-code]")

        # 2-layer overlay test: template-base + template-golang (zero conflicts)
        layered_dir = tmp_path / "demo-layered"
        if TEMPLATE_BASE.is_dir():
            copier_copy(
                TEMPLATE_BASE,
                layered_dir,
                {
                    "project_name": "demo-layered",
                    "project_description": "Three-layer Go harness test",
                    "lint_command": "./scripts/verify-golang.sh --lint",
                    "test_command": "./scripts/verify-golang.sh --unit",
                },
            )
            base_before = file_hashes(layered_dir)
            assert base_before, "template-base produced no files"

            copier_copy(
                TEMPLATE_ROOT,
                layered_dir,
                {
                    "project_type": "cli",
                    "project_name": "demo-layered",
                    "module_path": "github.com/to-be-continuous/demo-layered",
                    "ci_provider": "both",
                    "binary_cache": "cachix",
                },
                force=False,
            )
            after_overlay = file_hashes(layered_dir)
            for rel, digest in base_before.items():
                assert after_overlay.get(rel) == digest, (
                    f"Overlay modified template-base file: {rel}"
                )
            assert_common_layout(layered_dir)
            assert_github_ci(layered_dir, expected=True)
            assert_gitlab_ci(layered_dir, expected=True)
            print("PASS [overlay-2-layer-zero-conflict]")
        else:
            shutil.copytree(cli_dir, layered_dir)
            print("SKIP [overlay-template-base-absent]")

        # 3-layer child inheritance test (simulated template-grpc-golang)
        apply_simulated_grpc_child(layered_dir)

        if shutil.which("nix"):
            # Lock flake once and reuse lockfile across variants for deterministic speed.
            flake_lock = init_git_and_lock_flake(layered_dir)

            # Verify shellHook idempotent .gitignore.d sync into .git/info/exclude.
            run(["nix", "develop", "--command", "true"], cwd=layered_dir)
            exclude_file = layered_dir / ".git/info/exclude"
            exclude_first = exclude_file.read_text(encoding="utf-8")
            assert "10-golang.ignore" in exclude_first, "Missing 10-golang.ignore in .git/info/exclude"
            assert "20-grpc.ignore" in exclude_first, "Missing 20-grpc.ignore in .git/info/exclude"
            assert "*.pb.go.tmp" in exclude_first, "Missing child ignore pattern in .git/info/exclude"

            run(["nix", "develop", "--command", "true"], cwd=layered_dir)
            exclude_second = exclude_file.read_text(encoding="utf-8")
            assert exclude_first == exclude_second, ".git/info/exclude sync must be idempotent"
            print("PASS [shellhook-gitignore-idempotent]")

            # Verify 3-layer flake check + all verify-golang.sh gates + child hook.
            verify_nix_gates(layered_dir, "3-layer-cli-grpc", run_deep=True, check_hook=True)

            # Also verify template-base scripts/verify.sh delegates cleanly if present.
            if (layered_dir / "scripts/verify.sh").is_file():
                run(["nix", "develop", "--command", "./scripts/verify.sh"], cwd=layered_dir)
                print("PASS [template-base-verify-delegation]")

            # Verify library mode (deadcode -test and library build gate).
            init_git_and_lock_flake(lib_dir, shared_flake_lock=flake_lock)
            verify_nix_gates(lib_dir, "library", run_deep=True)

            # Verify service mode (hardened HTTP service + GitLab CI schema).
            init_git_and_lock_flake(svc_dir, shared_flake_lock=flake_lock)
            verify_nix_gates(svc_dir, "service", run_deep=False)

            # Verify include_starter_code=false renders a valid flake + lint/security checks.
            init_git_and_lock_flake(empty_dir, shared_flake_lock=flake_lock)
            verify_nix_gates(empty_dir, "no-starter-code", run_deep=False)

    return 0


if __name__ == "__main__":
    sys.exit(main())
