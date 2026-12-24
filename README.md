# template-golang

Strict, inheritable Copier template for modern Go (`cli`, `library`, or `service`) projects.
It overlays cleanly on top of `template-base` with zero file conflicts and exposes additive extension points for specialized child templates (`template-grpc-golang`, `template-gin-golang`, `template-k8s-golang`).

## Three-Layer Inheritance Architecture

| Layer | Answers File | Role |
|---|---|---|
| 1. `template-base` | `.copier-answers.yml` | Generic AI harness (`AGENTS.md`, Git hooks, worktrees, `scripts/verify.sh`) |
| 2. `template-golang` | `.copier-answers.golang.yml` | Modular Nix `flake-parts`, Go toolchain, `golangci-lint` v2, SAST/SCA, fuzz/PBT |
| 3. `template-<techno>-golang` | `.copier-answers.<techno>-golang.yml` | Framework extensions (`nix/parts/20-<techno>.nix`, `scripts/verify.d/*`, `policy/*`, `.agents/stack-<techno>.md`, `.gitignore.d/20-<techno>.ignore`) |

### Guaranteed Extension Points

- **Modular Nix `flake-parts`**: `flake.nix` auto-discovers every `nix/parts/*.nix` file. `00-harness.nix` defines composable `perSystem.harness.*` options; `10-golang.nix` adds Go tools; child templates add `20-<techno>.nix`.
- **Drop-in verification hooks**: `./scripts/verify-golang.sh` runs executable scripts in `scripts/verify.d/{lint,unit,security,deep}/*.sh`.
- **Extensible policies**: `--security` loads every `policy/*.rego` (Conftest Rego v1) and every `policy/semgrep-*.yml` (Semgrep).
- **Zero-conflict ignore and agent rules**: `.gitignore.d/*.ignore` syncs idempotently into `.git/info/exclude` via `shellHook`; `.agents/stack-golang.md` leaves room for child `.agents/stack-<techno>.md`.
- **Optional starter code**: Set `include_starter_code=false` when a child template provides its own `cmd/` and `internal/` layout.

## Quality Gates (`./scripts/verify-golang.sh`)

All gates use silent-on-success output (`PASS` / `FAIL`), `NIX_ABORT_ON_WARN=true`, `GOTOOLCHAIN=local`, and `GOWORK=off`:

1. **`--lint`**: `nix fmt -- --fail-on-change` (`nixfmt --strict`, `shfmt`, `taplo`, `gofumpt`), `statix`, `deadnix --fail`, `nixf-tidy`, `flake-checker`, `shellcheck --severity=style`, `yamllint -s`, `betterleaks dir . --redact`, CI validation (`check-jsonschema --builtin-schema gitlab-ci`, `actionlint`, `zizmor --persona=pedantic`), `go vet ./...`, `golangci-lint fmt --diff`, `golangci-lint run` (strict v2 schema), `nilaway ./...`, `deadcode` (`-test` in `library` mode), and `scripts/verify.d/lint/*.sh`.
2. **`--unit`**: `CGO_ENABLED=1 go test -mod=readonly -race -shuffle=on -count=1 -covermode=atomic -coverprofile=coverage.out ./...` (unit tests, `testing/synctest`, deterministic property tests, fuzz corpus replay), coverage threshold enforcement (`scripts/check-coverage.sh`), hardened reproducible static build check (`CGO_ENABLED=0 -trimpath -buildvcs=false -buildmode=pie -ldflags="-s -w"` for `cli`/`service`; `go build ./...` for `library`), and `scripts/verify.d/unit/*.sh`.
3. **`--security`**: `gosec` (SARIF), `govulncheck`, `osv-scanner` (SARIF), `semgrep` (`policy/semgrep-*.yml`), `conftest` (`policy/*.rego` on `go list -m -json all`), `trivy fs` (CycloneDX SBOM + vuln/secret/misconfig scan), and `scripts/verify.d/security/*.sh`.
4. **`--deep`** (alias `--fuzz`): bounded native fuzzing (`go test -run=^$ -fuzz=^Fuzz -fuzztime=...`) across every package with `Fuzz*` targets, `staticcheck -checks=all ./...`, and `scripts/verify.d/deep/*.sh`.
5. **`--all`**: runs `--lint`, `--unit`, `--security`, and `--deep` in order.

## Usage with `template-base`

```bash
# 1. Apply the generic AI harness
copier copy gh:to-be-continuous/template-base ./my-go-app \
  -d project_name=my-go-app \
  -d lint_command="./scripts/verify-golang.sh --lint" \
  -d test_command="./scripts/verify-golang.sh --unit"

# 2. Overlay template-golang (zero file conflicts)
copier copy gh:to-be-continuous/template-golang ./my-go-app \
  -d project_name=my-go-app

# 3. Initialize Git, lock flake inputs, and install hooks
cd ./my-go-app
git init && git add .
nix flake update && git add flake.lock
nix develop --command lefthook install

# 4. Run quality gates
nix flake check
nix develop --command ./scripts/verify-golang.sh --all
```

## Independent Updates

```bash
copier update -a .copier-answers.yml
copier update -a .copier-answers.golang.yml
```
