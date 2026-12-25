# Implementation Plan — `template-golang`

> This plan uses the state of the art in [docs/STATE_OF_THE_ART.md](docs/STATE_OF_THE_ART.md), the harness engineering base (`template-base`), and the conventions from `template-ansible` and `nix-template`.

## 1. Goal and Inheritance Contract (3 Layers)

`template-golang` is a strict Copier template for modern Go projects (**Go 1.26 / 1.27**) of type `cli`, `library`, or `service`:

- It **inherits from `template-base`** through Copier layering with no Git submodules and **zero file conflicts**.
- It **supports specialized child templates** (`template-gin-golang`, `template-grpc-golang`, `template-k8s-golang`) through dedicated additive extension points.

| Layer | Copier Answers File | Role |
|---|---|---|
| 1. `template-base` | `.copier-answers.yml` | Generic harness (AGENTS, hooks, worktrees, `verify.sh`) |
| 2. `template-golang` | `.copier-answers.golang.yml` | Go Nix `flake-parts`, `golangci-lint` v2, `nilaway`, `deadcode`, `govulncheck`, `osv-scanner`, fuzz/PBT |
| 3. `template-<techno>-golang` | `.copier-answers.<techno>-golang.yml` | Framework extensions (gRPC/Buf, Gin/HTTP, Operator SDK, Testcontainers, dedicated policies) |

### Guaranteed Inheritance Mechanisms

1. **Modular Nix `flake-parts` (`nix/parts/`)**: `flake.nix` automatically loads `nix/parts/*.nix` (`00-harness.nix`, `10-golang.nix`, and `20-<techno>.nix` for tools such as `buf`, `protoc`, or `sqlc`). `10-golang.nix` sets `GOTOOLCHAIN=local` and `GOWORK=off`. This stops CLI tools (`go get -tool`) from polluting the root `go.mod`.
2. **Additive check hooks (`scripts/verify.d/{lint,unit,security,deep}/*.sh`)** and **extensible policies (`policy/*.rego`, `policy/semgrep-*.yml`)**.
3. **Clean Go layout (`internal/` + conditional `cmd/`)**: The template creates no `pkg/` directory by default. A `service` or `grpc` child template extends `internal/` and `cmd/` with zero conflicts.
4. **Conflict-free agent rules and ignore files**: `.agents/stack-golang.md` locks the `golangci-lint` v2 schema to prevent v1 hallucinations. `.gitignore.d/10-golang.ignore` syncs into `.git/info/exclude`.
5. **`include_starter_code` option** (`bool`, default `true`): A child template can set this option to `false` to write its own starter code (`cmd/`, `internal/`) without overwrites.

## 2. Copier Variables (`copier.yml`)

- `_subdirectory: template`
- `_templates_suffix: .jinja`
- `_answers_file: .copier-answers.golang.yml`
- `project_type`: `cli` | `library` | `service` (default `cli`)
- `project_name`: `str`, matches `^[a-z][a-z0-9_-]*$`
- `module_path`: `str` (for example, `github.com/to-be-continuous/{{ project_name }}`)
- `project_description`: `str`
- `author`: `str` (default `Pythonpoison48`)
- `license`: `str` (default `MIT`)
- `default_branch`: `str` (default `main`)
- `min_coverage`: `int` (default `85`)
- `include_starter_code`: `bool` (default `true`)
- `ci_provider`: `both` | `github` | `gitlab` | `none` (default `both`)
- `binary_cache`: `cachix` | `attic` | `harmonia` | `niks3` | `none` (default `cachix`)

## 3. Repository Tree and Generated Files

```text
template-golang/
├── copier.yml
├── LICENSE
├── PLAN.md
├── README.md
├── docs/STATE_OF_THE_ART.md
├── .gitignore
├── .github/
│   ├── workflows/test-template.yml
│   └── zizmor.yml
├── tests/test_template.py
└── template/
    ├── {{ _copier_conf.answers_file }}.jinja
    ├── .agents/stack-golang.md.jinja
    ├── .envrc
    ├── .gitignore.d/10-golang.ignore
    ├── .golangci.yml.jinja                       (strict v2 schema: version: "2")
    ├── .yamllint.yml
    ├── LICENSE.jinja
    ├── README.md.jinja
    ├── go.mod.jinja
    ├── statix.toml
    ├── flake.nix.jinja
    ├── nix/parts/
    │   ├── 00-harness.nix
    │   └── 10-golang.nix.jinja
    ├── cmd/{{ project_name }}/main.go.jinja      (if include_starter_code && cli|service)
    ├── internal/core/                            (if include_starter_code && cli|service)
    │   ├── core.go.jinja
    │   ├── core_test.go.jinja                    (unit + rapid PBT + Fuzz + synctest/goleak)
    ├── core.go.jinja + core_test.go.jinja        (if include_starter_code && library)
    ├── policy/
    │   ├── golang.rego.jinja
    │   └── semgrep-golang.yml
    ├── scripts/
    │   ├── check-coverage.sh.jinja
    │   ├── check-nixf.sh
    │   ├── verify-golang.sh.jinja
    │   └── verify.d/{lint,unit,security,deep}/.gitkeep
    ├── .github/                                  (if ci_provider in [github, both])
    │   ├── zizmor.yml
    │   ├── actions/setup-nix-golang/action.yml.jinja
    │   └── workflows/{ci,lint,unit,security,deep}-golang.yml.jinja
    └── .gitlab-ci.yml + .gitlab/ci/golang-*.yml  (if ci_provider in [gitlab, both])
```

## 4. Quality Gate Layers (`./scripts/verify-golang.sh`)

All gates use the **silent-on-success** rule with `NIX_ABORT_ON_WARN=true`, `GOTOOLCHAIN=local`, and `GOWORK=off`.

1. **`--lint`**:
   - Nix, Shell, YAML, and CI base checks: `nix fmt -- --fail-on-change` (includes `gofumpt`, `nixfmt --strict`, `shfmt`, `taplo`), `statix`, `deadnix --fail`, `check-nixf.sh`, `flake-checker`, `shellcheck --severity=style`, `yamllint -s`, `betterleaks dir . --redact`, `gitlab-ci` schema, `actionlint`, and `zizmor --persona=pedantic`.
   - Go static checks: `go vet ./...`, `golangci-lint run` (strict v2 schema: `errcheck`, `errorlint`, `wrapcheck`, `staticcheck`, `revive`, `gocritic`, `gosec`, `bodyclose`, `noctx`, `contextcheck`, `nilerr`, `nilnil`, `exhaustive`, `modernize`, `depguard`, `forbidigo`, `nolintlint` with `require-specific` and `require-explanation`, `cyclop`, `gocognit`, `sloglint`, `usetesting`), `nilaway ./...`, and `deadcode ./...` (`-test` in `library` mode).
   - Hooks in `scripts/verify.d/lint/*.sh`.
2. **`--unit`**:
   - Run `CGO_ENABLED=1 go test -mod=readonly -race -shuffle=on -count=1 -covermode=atomic -coverprofile=coverage.out ./...`. This runs unit tests, `testing/synctest`, `Fuzz*` corpus replay, PBT tests, and goroutine leak checks.
   - Check the coverage floor (`scripts/check-coverage.sh` ≥ `min_coverage` %).
   - Check the hardened reproducible build (`CGO_ENABLED=0 go build -mod=readonly -trimpath -buildvcs=false -buildmode=pie -ldflags="-s -w" ./...` for `cli` and `service`, or `go build ./...` for `library`).
   - Hooks in `scripts/verify.d/unit/*.sh`.
3. **`--security`**:
   - `gosec -fmt sarif -out gosec.sarif ./...` (Go SAST).
   - `govulncheck ./...` (official call-graph CVE check).
   - `osv-scanner scan source --format sarif --output osv.sarif .` (when lockfiles or dependencies exist; offline-safe if network access is unavailable).
   - `semgrep` with `policy/semgrep-*.yml`.
   - `conftest test --policy policy` on JSON from `go list -m -json all`. This checks for forbidden local `replace` directives, minimum Go version, and allowed licenses or modules.
   - `trivy fs`: generate a CycloneDX SBOM (`sbom-golang.cdx.json`) and scan for vulnerabilities, secrets, and misconfigurations.
   - Hooks in `scripts/verify.d/security/*.sh`.
4. **`--deep`** (alias `--fuzz`):
   - Run a bounded native fuzzing campaign on all `Fuzz*` targets (`go test -run=^$ -fuzz=. -fuzztime=5s` for each package with a fuzzer).
   - Run `staticcheck -checks=all ./...`.
   - Hooks in `scripts/verify.d/deep/*.sh`.
5. **`--all`**: runs `--lint`, `--unit`, `--security`, and `--deep`.

## 5. Checked Nix Packages (`nixos-unstable`)

- `00-harness.nix`: common base (18 checked tools).
- `10-golang.nix`: `go`, `gopls`, `golangci-lint` (v2.16.0), `gofumpt`, `gci`, `gotools` (`deadcode`), `go-tools` (`staticcheck`), `nilaway`, `govulncheck`, `gosec`, `osv-scanner`, `gcc` (needed for `CGO_ENABLED=1 go test -race`).
- `treefmt`: `programs.nixfmt` (`strict = true`), `programs.shfmt`, `programs.taplo`, `programs.gofumpt`.

## 6. Test and Check Plan (`tests/test_template.py`)

1. Render `cli` (`ci_provider=both`) and check `cmd/`, `internal/core/`, and `.golangci.yml` v2.
2. Render `library` (`ci_provider=none`) and check that `cmd/` does not exist.
3. Render `service` (`ci_provider=gitlab`) and render with `include_starter_code=false`.
4. **Two-layer overlay test**: layer `template-base` and `template-golang` with zero conflicts.
5. **Three-layer inheritance test**: add a mock child layer (`nix/parts/20-grpc.nix`, `scripts/verify.d/lint/50-grpc.sh`, `policy/grpc.rego`, `.agents/stack-grpc.md`, `.gitignore.d/20-grpc.ignore`). Then run `nix flake update`, `nix flake check`, and `./scripts/verify-golang.sh` with `--lint`, `--unit`, `--security`, and `--deep`.
