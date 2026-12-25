# State of the Art 2025–2026: Quality, Security, and Harness Engineering for Go (`template-golang`)

> **Scope**: Reference technical analysis for the design of an inheritable Copier template (`template-golang`). This template targets services, CLI tools, and libraries written in modern Go (Go 1.23 to 1.26). It layers on top of `template-base` and acts as the base for specialized templates (`template-gin-golang`, `template-grpc-golang`, `template-k8s-golang`).
>
> **Conventions**: This document uses ASD-STE100 Simplified Technical English (clear, active, and structured). All code comments and snippets also follow ASD-STE100.

---

## 1. Executive Summary

### 1.1 Maturity by Discipline in 2026

In 2026, the Go ecosystem combines a cohesive official toolchain with mature community analyzers. The official toolchain includes `go test`, `go vet`, `go fix`, `govulncheck`, `deadcode`, and native fuzzing. Key community analyzers include `golangci-lint` v2, `nilaway`, `gosec`, `rapid`, `goleak`, and `gremlins`. Still, four areas remain hard for an AI agent harness: no null safety, CGO overhead for `-race`, transitive `go.mod` pollution, and the `golangci-lint` v1/v2 split.

| Discipline | Maturity (2026) | Core Tools | Integration Level in `template-golang` |
| :--- | :--- | :--- | :--- |
| **Build, Dependencies, and Formatting** | **Very high** | `go.mod`/`go.sum`, `gofumpt`, `gci`, `treefmt-nix`, `buildGoModule` | **Blocking** (`--lint` gate and Nix build) |
| **Compiler, `go vet`, and Meta-Linting** | **Very high** | `go vet`, `golangci-lint` v2 (`version: "2"`), `modernize`, `go fix` | **Blocking** (`--lint` gate) |
| **Advanced Static Analysis and Architecture** | **High** | `nilaway`, `deadcode`, `depguard`, `go-arch-lint` | **Blocking** (`deadcode`, `depguard`) / **Recommended** (`nilaway`) |
| **Security SAST, SCA, Secrets, and Supply Chain** | **Very high** | `gosec` (taint G7xx), `govulncheck`, `osv-scanner` v2, `trivy`, `betterleaks`, `conftest` | **Blocking** (`--security` gate, SARIF export) |
| **Dynamic Testing, Concurrency, and Coverage** | **Very high** | `go test -race -shuffle=on`, `testing/synctest`, `goleak`, `mockery` v3 / `mockgen` | **Blocking** (`--unit` gate) |
| **Fuzzing, PBT, and Mutation Testing** | **High** (Fuzz/PBT) / **Medium+** (Mutation) | `go test -fuzz`, `pgregory.net/rapid`, `gremlins` (`--diff`), `ooze` | **Blocking** (fuzz regression corpus + PBT) / **Optional on PR** (mutation) |
| **Formal Verification and Research** | **Specialized** | `Gobra` (ETH Zurich), `FizzBee`, `go-deadlock`, `GCatch`/`GoAT` | **Opt-in** (critical components and distributed systems) |
| **Harness Engineering and Copier Inheritance** | **Emerging and strategic** | `nix/parts/golang.nix`, `scripts/verify.d/`, `.agents/stack-golang.md` | **Structural** (template architecture) |

### 1.2 Key Shifts in 2025–2026

Four major changes redefine best practices for a Go template in 2026:

1. **Fast evolution of the standard library and compiler (Go 1.24 → Go 1.26)**:
   - **Go 1.24 (February 2025)**: Adds the `tool` directive in `go.mod` and `os.Root` to block directory traversal (`../`). Adds `t.Context()`, `t.Chdir()`, `b.Loop()`, and `weak.Pointer`. Includes native FIPS 140-3 crypto (`crypto/fips140`, `GOFIPS140`, `GODEBUG=fips140=only`), post-quantum `crypto/mlkem`, the `tests` analyzer in `go vet`, and experimental `testing/synctest`.
   - **Go 1.25 (August 2025)**: Stabilizes **`testing/synctest`** with `synctest.Test(t, func(t *testing.T) { ... })`, which replaces experimental `synctest.Run`. Adds `sync.WaitGroup.Go()` to prevent missed `Add`/`Done` calls. Adapts `GOMAXPROCS` automatically to Linux container cgroup CPU limits. Adds the `ignore` directive in `go.mod`, the `waitgroup` and `hostport` analyzers in `go vet`, and the experimental *Green Tea* garbage collector (`GOEXPERIMENT=greenteagc`).
   - **Go 1.26 (February 2026)**: Uses the **Green Tea** garbage collector by default (10% to 40% less GC overhead; turn it off with `GOEXPERIMENT=nogreenteagc`). Rewrites **`go fix`** on the `go/analysis` engine with modernization analyzers and `//go:fix inline`. Adds compile-time typed **`errors.AsType[T](err)`**, **`new(expr)`** to allocate pointers from literals or expressions, `t.ArtifactDir()`, and `testing/cryptotest`.

2. **Breaking redesign of `golangci-lint` v2 (March 2025 → v2.11+ in 2026)**:
   - The `.golangci.yml` schema now needs `version: "2"` at the top of the file.
   - Formatters (`gofmt`, `gofumpt`, `goimports`, `gci`) move out of `linters` into a dedicated `formatters:` section run by `golangci-lint fmt`.
   - All implicit v1 exclusions are gone. You must explicitly declare `linters.exclusions.presets` (`comments`, `common-false-positives`, `std-error-handling`, `legacy`) and `linters.exclusions.rules`.
   - SARIF output moves to `output.formats.sarif.path` (a YAML object, not a list). The CLI flag changes from `--out-format` to `--output.sarif.path=...`.
   - `golangci-lint` v2.6.0 and later include the **`modernize`** analyzer from `gopls` natively.

3. **Growth of taint analysis and reachability analysis**:
   - `govulncheck` and `osv-scanner` v2 analyze the Go call graph. They report only vulnerabilities that application code can actually reach, with native SARIF v2.1.0 export.
   - `gosec` includes a taint analysis engine built on SSA and a CHA call graph (`G701` SQL injection, `G702` command injection, `G703` path traversal).

4. **Targeted defense against AI-generated regressions**:
   - Large language models (LLMs) often leave orphan helper functions, overuse `//nolint`, and write outdated `golangci-lint` v1 configs. Combining `deadcode`, `nolintlint`, `modernize`, `gremlins --diff`, and `testing/synctest` closes these exact gaps.

---

## 2. Detailed Taxonomy (8 Categories)

### Category 1 — Build, Dependency Management, Nix Reproducibility, and Formatting

#### Module Management (`go.mod`, `go.sum`, `go.work`) and the `tool` Directive

Go uses Minimal Version Selection (MVS) to build a minimal dependency graph. `go.sum` and the `GOSUMDB` transparency log (`sum.golang.org`) cryptographically check every dependency. To keep builds strict and hermetic:

- **Read-only lock**: Always run CI builds and tests with `-mod=readonly`. This blocks silent edits to `go.mod` or `go.sum`.
- **`toolchain` directive**: Declare the minimum Go version (`go 1.25.0`) in `go.mod`, and let Nix supply the compiler binary. Set `GOTOOLCHAIN=local` in the Nix `devShell` so Go does not download another toolchain at runtime.
- **Trap of the `tool` directive (Go 1.24+) — transitive pollution**: `go get -tool` replaces the old `tools.go` pattern. But adding heavy tools (`golangci-lint`, Kubernetes generators, or Protobuf generators) to the root `go.mod` mixes their transitive dependencies with application code. This inflates `go.sum`, causes version conflicts, and creates false SCA alerts.
  - **Architecture rule for `template-golang`**: Supply all check CLI tools through **Nix (`nix/parts/golang.nix`)**. If a child template must pin a Go generator missing from Nixpkgs, isolate it in `tools/go.mod`. Run it with `go tool -modfile=tools/go.mod <tool>` and exclude `./tools` with `ignore ./tools` (Go 1.25+) or a separate directory.
- **Workspaces (`go.work`)**: Workspaces help during local multi-module work, but they conflict with `-mod=vendor` in Nix builds. Never commit `go.work` in a single-module repository. Set `GOWORK=off` in Nix derivations and CI scripts.

#### Static and Bit-for-Bit Reproducible Builds

To build hardened, reproducible Linux binaries (`amd64` / `arm64`) for `scratch` or distroless containers:

```bash
# Build a static, position-independent, and bit-for-bit reproducible Go binary.
COMMIT_DATE="$(git log -1 --format=%cd --date=iso-strict)"
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build \
  -mod=readonly \
  -trimpath \
  -buildmode=pie \
  -buildvcs=false \
  -ldflags="-s -w -X main.version=${VERSION} -X main.commitDate=${COMMIT_DATE}" \
  -o bin/app ./cmd/app
```

- `CGO_ENABLED=0` removes all dynamic links to host `glibc` or `musl`.
- `-trimpath` removes absolute host filesystem paths from the binary.
- `-buildmode=pie` builds a position-independent executable compatible with ASLR on `linux/amd64` and `linux/arm64` using the internal Go linker.
- `-buildvcs=false` stops local Git state (dirty tree) from breaking reproducibility.
- Never inject `$(date)` into `-ldflags`. Use the Git commit date or `SOURCE_DATE_EPOCH` instead.

#### Nix Reproducibility: `buildGoModule` vs `gomod2nix`

| Criterion | `pkgs.buildGoModule` (Nixpkgs standard) | `gomod2nix` (`nix-community/gomod2nix`) |
| :--- | :--- | :--- |
| **Mechanism** | Two-phase fixed-output derivation (FOD) with one global `vendorHash` | Generates `gomod2nix.toml` to fetch each module separately |
| **Nixpkgs integration** | Native (`pkgs.buildGoModule`, `pkgs.buildGo125Module`, and similar) | Needs an external flake input |
| **Cache granularity** | Any change in `go.mod` invalidates the full `vendorHash` | Caches each dependency separately |
| **AI agent friction** | Low (update one hash when adding a dependency) | Medium (must run `gomod2nix generate` after each `go get`) |
| **`template-golang` verdict** | **Default choice** (with `env.GOWORK = "off";` and `env.CGO_ENABLED = 0;`) | **Advanced option** for large Go monorepos under Nix |

#### Formatting: `gofmt`, `gofumpt`, `goimports`, `gci`, and `treefmt-nix`

- **`gofmt`**: Minimal standard included in the Go toolchain. It is not strict enough alone for a strict harness.
- **`gofumpt`** (`pkgs.gofumpt`): Strict superset of `gofmt`. It removes extra blank lines, normalizes `0o` octal literals, simplifies expressions, and matches rules to the Go version.
- **`gci`** (`pkgs.gci`): Enforces a deterministic, custom order for import groups (`standard`, `default`, `localmodule`). `goimports` is less strict on import grouping.
- **Recommended setup**: Set up `gofumpt` and `gci` in the `formatters:` section of `.golangci.yml` (v2). Also set `programs.gofumpt.enable = true;` in `treefmt-nix` (`nix/parts/golang.nix`). This keeps `nix fmt` and `golangci-lint fmt` aligned.

---

### Category 2 — Compiler, `go vet`, and Semantic Meta-Linters

#### The Go Compiler and `go vet`

The Go compiler already rejects unused imports, unused local variables, and implicit type conversions. The official `go vet` tool adds `go/analysis` checks on top of the compiler:

- **Key default analyzers (2025–2026)**: `copylocks` (copying a `sync.Mutex`), `printf` (format strings), `stdversion` (APIs newer than the `go` directive in `go.mod`), `tests` (Go 1.24: invalid test, benchmark, or fuzz signatures), `waitgroup` (Go 1.25: `wg.Add` called inside a goroutine), `hostport` (Go 1.25: `host:port` string concat breaking IPv6 instead of `net.JoinHostPort`), `nilfunc`, `loopclosure`, and `unreachable`.
- **Extra analyzers (`golang.org/x/tools`)**: `shadow` finds shadowed variables such as `err` redeclared in an inner block. `nilness` finds clear intraprocedural `nil` dereferences. Enable `shadow` and `nilness` through `linters.settings.govet` in `golangci-lint` v2 instead of running them separately.

#### `golangci-lint` v2: Architecture and Strict Linter Set

`golangci-lint` v2 is the core static analysis tool for Go. In an inheritable Copier template, set `linters.default: none` and list enabled linters explicitly. This stops a minor `golangci-lint` upgrade from turning on a noisy linter across all child repositories.

**Recommended linter set for `template-golang`**:

| Group | Enabled Linters | Role and Reason |
| :--- | :--- | :--- |
| **Correctness and errors** | `errcheck`, `errorlint`, `wrapcheck`, `nilerr`, `nilnil`, `govet` (with `shadow`, `nilness`) | Stops ignored errors, enforces `errors.Is`/`errors.As`/`%w`, and enforces error context across package boundaries (`wrapcheck`). Finds `return nil` after `if err != nil` (`nilerr`) and ambiguous `return nil, nil` (`nilnil`). |
| **Resource leaks and context** | `bodyclose`, `sqlclosecheck`, `rowserrcheck`, `noctx`, `contextcheck` | Makes sure code closes HTTP bodies (`resp.Body.Close()`) and SQL cursors. Enforces `context.Context` propagation in HTTP, SQL, and exec calls. |
| **Semantics and deep quality** | `staticcheck`, `revive`, `gocritic`, `exhaustive`, `unconvert`, `unparam`, `prealloc`, `modernize` | Finds subtle bugs (`staticcheck` SA/S/ST/QF) and enforces idiomatic Go (`revive`, `gocritic`). Checks `switch` exhaustiveness on enums (`exhaustive`), flags unused parameters (`unparam`), and modernizes code for Go 1.24–1.26 (`modernize`). |
| **Built-in SAST security** | `gosec` | Runs AST rules and taint analysis (`G701`–`G703`) on application code. |
| **Architecture and AI hygiene** | `depguard`, `forbidigo`, `nolintlint`, `cyclop`, `gocognit` | Blocks deprecated or out-of-bounds packages (`depguard`), plus `fmt.Print*` and `http.DefaultClient` (`forbidigo`). Forces a named linter and reason on every `//nolint` (`nolintlint`). Caps cyclomatic and cognitive complexity (`cyclop`, `gocognit`). |
| **Logging and tests** | `sloglint`, `testifylint`, `usetesting`, `thelper`, `tparallel` | Standardizes `log/slog` (`sloglint`) and checks `testify` assertions. Enforces `t.TempDir()`, `t.Setenv()`, `t.Context()`, and `t.Chdir()` (`usetesting`), plus `t.Helper()` in test helpers. |

**Key trade-offs (linters to use with care)**:
- **`exhaustruct`**: Forces explicit initialization of *all* struct fields. It helps for critical domain types (DTOs, commands, events), but creates heavy noise on standard library structs (`http.Server`, `http.Client`, `tls.Config`) and tests. **Recommendation**: Keep it off by default, or enable it only on `internal/domain/...` with an allowlist.
- **`ireturn`**: Blocks returning interfaces ("accept interfaces, return structs"). It creates false positives on generics, errors, and external package factories. **Recommendation**: Enable with `allow: [anon, error, empty, stdlib, generic]`, or keep it opt-in per project.
- **`wrapcheck`**: Can slow down small internal helpers unless you ignore internal module packages. Set `ignore-package-globs` for the repository's internal error packages.

**SARIF output in v2**:
- CLI: `golangci-lint run --output.sarif.path=reports/golangci-lint.sarif`
- In `.golangci.yml` v2: use the `output.formats.sarif.path` block.

---

### Category 3 — Advanced Static Analysis, Bug Finding, Architecture, and Dead Code

1. **Uber `nilaway` (`pkgs.nilaway`)**:
   - Interprocedural, cross-package static analyzer built on `go/analysis`. Uber developed and deployed it at scale to prevent nil pointer dereference panics at compile time.
   - It tracks `nil` propagation across structs, slices, maps, channels, and `(val, err)` function returns.
   - **Recommended integration**: Standard `golangci-lint` binaries do not include `nilaway`. Adding it as a plugin (`go.uber.org/nilaway/cmd/gclplugin`) needs a custom build. In `template-golang`, run **`nilaway ./...` as a standalone binary from `pkgs.nilaway`** in `--security` or advanced `--lint`. This removes the need to build a custom `golangci-lint` binary.

2. **`golang.org/x/tools/cmd/deadcode` (`pkgs.gotools`)**:
   - Official Go team tool using Rapid Type Analysis (RTA). It builds the global call graph from `main` functions and reports every unreachable function.
   - **Key role in an AI harness**: AI agents often leave orphan helper functions after refactoring. The Go compiler does not flag unused package functions, so `deadcode` removes this dead code early in `--lint`.
   - **Behavior by `project_type`**: For `cli` or `service`, run `deadcode ./...`. For `library` (no `package main`), `deadcode` finds no entry point. Use `deadcode -test ./...` (which treats tests as roots) or skip this check for exported public API functions.

3. **Standalone `staticcheck` (`pkgs.go-tools`)**:
   - Long-standing Go static analysis reference by Dominik Honnef. `golangci-lint` v2 already includes it. You only need the standalone binary (`pkgs.go-tools`) if a project runs `staticcheck` outside `golangci-lint`.

4. **Architecture boundaries: `depguard` vs `go-arch-lint`**:
   - **`depguard`** (built into `golangci-lint` v2): Checks import rules by file path (`files:` + `deny:` / `allow:`). It isolates `internal/domain` from infrastructure drivers (for example, blocking `net/http` or `database/sql` in the domain) with **zero extra binaries**.
   - **`go-arch-lint`** (`fe3dback/go-arch-lint`, `.go-arch-lint.yml` v3 schema): Formally models Hexagonal, Clean, or DDD components with a visual graph and strict dependency checks. It is not in Nixpkgs. Reserve it for complex microservice child templates (`template-grpc-golang`, `template-gin-golang`) through a local `buildGoModule` derivation.

5. **`fieldalignment`, `gocyclo`/`gocognit`, and `gopls`**:
   - **`fieldalignment`** (`golang.org/x/tools/go/analysis/passes/fieldalignment`): Optimizes memory alignment of struct fields. **Do not enable it as a global blocking gate**. Reordering fields to save 8 bytes breaks logical grouping and related comments. Use it only on hot structs found with `pprof` profiling.
   - **`cyclop` / `gocognit`**: Built into `golangci-lint` v2 (recommended limits: cyclomatic complexity ≤ 15, cognitive complexity ≤ 20). They replace standalone `gocyclo` binaries.
   - **`gopls` (`pkgs.gopls`) and `go fix` (Go 1.26)**: `gopls check` and `go fix -diff ./...` expose the same modernization analyzers as the IDE. This gives one automatic fix loop across editor and CI.

---

### Category 4 — SAST Security, Binary Hardening, Policy-as-Code, Secrets, and Supply Chain

#### SAST, Vulnerabilities, and Reachability Analysis

1. **`govulncheck` (`pkgs.govulncheck`) — official Go tool**:
   - Queries the official `vuln.go.dev` database and analyzes the call graph. It separates vulnerabilities present in `go.mod` from those that called symbols can actually **reach**.
   - Supports source mode (`govulncheck -format=sarif ./...`) and compiled binary mode (`govulncheck -mode=binary ./bin/app`). Outputs native SARIF v2.1.0.
2. **`gosec` (`pkgs.gosec` and built into `golangci-lint`)**:
   - Combines classic AST rules (`G101`–`G602`: weak crypto, insecure RNG, `tls.Config{InsecureSkipVerify: true}`, wide file permissions) with **SSA/CHA taint analysis** (`G701` SQL injection, `G702` command injection, `G703` path traversal).
   - Exports native SARIF in standalone mode (`gosec -fmt sarif -out reports/gosec.sarif ./...`). Running it inside `golangci-lint` reuses AST and type loading. Note that `gosec` upgrades can tighten `G703` and flag paths not confined by `os.Root`.
3. **`osv-scanner` v2 (`pkgs.osv-scanner`)**:
   - Multi-ecosystem scanner from Google (`osv-scanner scan source --format sarif --output-file reports/osv.sarif .`).
   - Runs Go call analysis by default. It also scans other manifests in the repository, such as container images, secondary lockfiles, and CI actions.
4. **`Trivy` (`pkgs.trivy`)**:
   - Completes the supply chain checks:
     - Scans the filesystem and containers (`trivy fs --format sarif --output reports/trivy.sarif .`).
     - Generates a **CycloneDX SBOM** from `go.mod` and `go.sum` (`trivy fs --format cyclonedx --output reports/sbom.cdx.json .`).
     - Scans **compiled Go binaries** directly. Go embeds module metadata in binaries through `runtime/debug.BuildInfo`, so Trivy can scan the final production artifact.
5. **`Semgrep` (`pkgs.semgrep`) and `CodeQL`**:
   - **Semgrep**: Helps write custom rules quickly in YAML with `--sarif` output (for example, an auth middleware check for Gin or Echo routes). Community Edition runs intraprocedural taint analysis; interprocedural analysis needs Semgrep Pro.
   - **CodeQL**: Benchmark for whole-program interprocedural taint analysis using a compile-time relational database. It is too slow for a local AI agent loop, so **run it only in GitHub or GitLab CI**.
6. **`betterleaks` (`pkgs.betterleaks`)**:
   - Fast, low-footprint modern secret scanner (a high-performance alternative to Gitleaks), available directly in Nixpkgs. It scans source code and Git history. Inherit it from `template-base` and run it again in `--security`.

#### Policy-as-Code (`OPA / Conftest`) and Application/Binary Hardening

- **`OPA / Conftest` (`pkgs.conftest`)**: Runs Rego policies (`policy/*.rego`) on structured repository files:
  - Checks dependency metadata with `go list -m -json all | conftest test --parser json -p policy/gomod -`. This blocks local-path `replace` directives in CI, incompatible licenses, or unapproved major versions.
  - Checks `Containerfile`/`Dockerfile` files (`scratch` or distroless final image, non-root user, no shell) and CI manifests.
- **Native Go hardening (2025–2026)**:
  - **`os.Root` (Go 1.24+)**: Replaces fragile `filepath.Clean` + `strings.HasPrefix` checks. It blocks directory escape (`CWE-22`) and cleanly resolves `gosec G703` findings.
  - **FIPS 140-3 crypto (`crypto/fips140`)**: Builds reproducible FIPS-compatible binaries with `GOFIPS140=v1.0.0` (or `latest`) and strict `GODEBUG=fips140=only` for regulated services.
  - **Binary hardening**: Use `-buildmode=pie`, `CGO_ENABLED=0`, and `-trimpath`. Keep `GOSUMDB=sum.golang.org` active (never set `GOSUMDB=off` in CI).

---

### Category 5 — Dynamic Analysis, Race Detector, Unit Tests, Mocking, and Coverage

#### Strict Test Runs and Data Race Detection

The canonical `--unit` command combines dynamic race detection, anti-flakiness flags, and atomic coverage:

```bash
# Enable CGO for the Go race detector and enforce shuffled, uncached execution.
CGO_ENABLED=1 go test \
  -mod=readonly \
  -race \
  -shuffle=on \
  -count=1 \
  -timeout=5m \
  -covermode=atomic \
  -coverprofile=coverage.out \
  ./...
```

- **`-race`**: Instruments memory accesses with ThreadSanitizer (TSan). **Important Nix note**: `-race` needs **`CGO_ENABLED=1`** and a C compiler (`stdenv.cc` / `gcc`) in the `devShell`, while production builds use `CGO_ENABLED=0`. As a result, the harness must set `CGO_ENABLED` separately for test and build.
- **`-shuffle=on`**: Randomizes test order and prints a reproducible seed (`-shuffle=<seed>`) to reveal hidden coupling on global state.
- **`-count=1`**: Disables the `go test` result cache during final check gates.
- **`-covermode=atomic`**: Only coverage mode that is safe under concurrency with `-race`.

#### Deterministic Concurrency: `testing/synctest` and `goleak`

- **`testing/synctest` (stable since Go 1.25)**: Runs a concurrent test block inside an isolated "bubble" with a virtual clock. When all goroutines in the bubble block (`time.Sleep`, `time.After`, channels, mutexes), the clock jumps instantly to the next scheduled time event with no real wait. `synctest.Wait()` makes sure concurrent state settles before assertions. This removes fragile `time.Sleep(100 * time.Millisecond)` calls in retry, timeout, rate-limiter, and TTL cache tests.
- **`go.uber.org/goleak`**: Automatically finds any goroutine still running at the end of a test package (`goleak.VerifyTestMain(m)`) or a single test (`defer goleak.VerifyNone(t)`). Combined with `t.Context()` (Go 1.24+), it forms a strong barrier against LLM-generated goroutine leaks.

#### Assertions, Mocking, Integration Tests, and Coverage

- **Standard library vs `stretchr/testify`**: Go 1.24–1.26 adds strong helpers to `testing` (`t.Context()`, `t.Chdir()`, `t.TempDir()`, `t.Cleanup()`, `t.ArtifactDir()`, `b.Loop()`). For a **library** (`project_type: library`), prefer zero external dependencies (pure `testing`) to keep consumers' `go.mod` clean. For a **service** or **CLI**, you can use `stretchr/testify` (`require` / `assert`) under strict `testifylint` checks.
- **Mocking**:
  - **Hand-written fakes**: Prefer hand-written fakes for small idiomatic interfaces (1 to 3 methods).
  - **`mockery` v3 (`pkgs.go-mockery`)**: Driven by a single `.mockery.yaml` file with no scattered `//go:generate` comments. It is fast and integrates well with `testify`.
  - **`go.uber.org/mock` (`pkgs.mockgen`)**: Official Uber successor to `golang/mock`, focused on strict call expectations (`EXPECT().Method(...).Times(1)`).
- **`testcontainers-go`**: Starts real services (PostgreSQL, Redis, Kafka, NATS) in short-lived containers. Reserve it for **child templates** (`template-gin-golang`, `template-grpc-golang`) behind `//go:build integration` and a dedicated `--integration` gate. This keeps `--unit` fast with no Docker daemon.
- **Coverage thresholds**: Parse the `total:` line of `go tool cover -func=coverage.out` in `scripts/verify.d/`. Set a configurable floor (for example, `MIN_COVERAGE=80` by default, overridable per project).

---

### Category 6 — Fuzzing, Property-Based Testing (PBT), Mutation Testing, and Chaos

#### Native Coverage-Guided Fuzzing (`go test -fuzz`)

Go builds a coverage-guided fuzzer directly into `go test`:
- Write `FuzzXxx(f *testing.F)` functions in standard `*_test.go` files.
- Go automatically replays seed inputs (`f.Add(...)`) and saved crash cases in `testdata/fuzz/FuzzXxx/` on every `go test ./...` run as deterministic regression tests.
- A dedicated `--fuzz` gate runs a bounded campaign in CI or before merge (for example, `go test -fuzz=^Fuzz -fuzztime=30s -fuzzminimizetime=5s ./...`). Target parsers, decoders, input validators, and serialization logic first.

#### Property-Based Testing (PBT): `pgregory.net/rapid`

`pgregory.net/rapid` is the leading PBT library for Go in 2025–2026 (inspired by Python's *Hypothesis*):
- **Generic typed generators** (`rapid.SliceOf`, `rapid.MapOf`, `rapid.IntRange`, `rapid.Custom`) with no fragile reflection.
- **Built-in shrinking**: Automatically shrinks failing inputs to the smallest example that breaks the invariant.
- **Stateful / model-based testing**: Use `rapid.StateMachineActions(m)` and `t.Repeat(...)` to compare a concurrent or optimized implementation against a simple reference model. It runs random operation sequences and checks invariants after each transition.
- **Comparison**: Standard-library `testing/quick` is frozen, lacks shrinking, and cannot express complex generators. `gopter` predates Go generics and has dated ergonomics. `rapid` beats both and integrates natively with `go test` and `go test -fuzz` through `rapid.MakeFuzz`.

#### Mutation Testing (2025–2026 Check)

Line coverage measures code that tests run, not the strength of assertions. AI agents often write shallow tests with weak assertions. Mutation testing measures how well a test suite catches real faults:

| Tool | Maintenance (2025–2026) | Strengths | Limits and Nixpkgs Status | `template-golang` Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **`gremlins`** (`go-gremlins/gremlins`) | **Active** (v0.6.x+) | `--diff <ref>` flag to mutate only a PR/agent diff, `test-selection: true`, `.gremlins.yaml`, efficacy thresholds (`threshold.efficacy`), native AI agent plugins | Still `0.x` (minor CLI/config changes possible); **not in Nixpkgs** (simple `buildGoModule` package) | **Recommended** in `--mutation` gate (PR / quality check) |
| **`ooze`** (`gtramontina/ooze`) | **Active** | Pure Go library (`viruses.Virus`) run inside a Go test, extensible with domain rules, zero external binary | Less tooling for Git `--diff` filtering in CI | **Light alternative** for libraries |
| **`gooze`** (`gooze.dev`) | **Active** (emerging) | Incremental cache, CI sharding, OCI baselines, built for large monorepos | Young ecosystem; not in Nixpkgs | **Watch** for monorepos |
| **`go-mutesting`** (`zimmski` / `avito-tech`) | **Low / legacy** | Early pioneer (HTML/JSON reports at Avito) | No native `--diff` or modern test selection | **Not recommended** (replaced by `gremlins`) |

#### Chaos and Fault Injection

For distributed child templates (`template-grpc-golang`, `template-k8s-golang`), combine `testcontainers-go` with **Toxiproxy** (latency, TCP drops, bandwidth caps) in integration tests. Use **Chaos Mesh** on Kubernetes.

---

### Category 7 — Formal Verification, Contracts, Memory Model, and Research (2022–2026)

1. **Go memory model (revised in 2022) and typed primitives**:
   - The Go memory model guarantees sequential consistency for data-race-free programs (DRF-SC) and formalizes `sync/atomic` guarantees.
   - Enforce typed atomic wrappers (`atomic.Bool`, `atomic.Int64`, `atomic.Pointer[T]`) instead of low-level functions on raw pointers.

2. **`Gobra` (ETH Zurich — Programming Methodology Group)**:
   - Modular deductive verifier for Go based on **separation logic**. It translates annotated Go (preconditions, postconditions, loop invariants, memory permissions) into the **Viper** intermediate language and solves proofs with the **Z3** SMT solver.
   - Proves data-race freedom, memory safety, crash freedom, and functional properties mathematically. Teams proved it in production on critical network code such as the SCION router.
   - **Positioning**: Too heavy for the generic `template-golang` base, but a reference opt-in tool for cryptographic cores, protocol parsers, or routing engines.

3. **`FizzBee` and TLA+ / PlusCal**:
   - **FizzBee** uses a Python/Starlark-like syntax that is easier to learn than TLA+. It models distributed protocols, checks safety and liveness invariants, draws execution diagrams, and drives **model-based testing (MBT) directly against Go code**.
   - Complements TLA+ to check distributed service designs (workflows, sagas, distributed locks, idempotent queues) before or during AI agent implementation.

4. **Deadlock detection and academic work (2021–2026)**:
   - **`sasha-s/go-deadlock`**: Drop-in replacement for `sync.Mutex` and `sync.RWMutex`. It tracks lock acquisition order at runtime and reports lock-order cycles before a real deadlock occurs. Integrate it behind a build tag (`//go:build deadlock`) in an internal `internal/syncx` wrapper.
   - **Major academic work on Go concurrency**:
     - **`GCatch`** (ASPLOS): Constraint-based SSA static analyzer for Blocking Misuse-of-Channel (BMOC) bugs. It found real deadlocks in Kubernetes, Docker, and gRPC.
     - **`GFix`**: Automatic patch synthesis engine for channel bugs found by `GCatch`.
     - **`GoAT`**: Hybrid analyzer combining dynamic tracing of Go primitives (channels, mutexes, `WaitGroup`) with smart scheduler perturbation to expose rare goroutine interleavings.
   - These academic tools are hard to keep running in industrial CI. Still, they directly shape our harness rules: prefer `errgroup`, `context.Context`, `wg.Go()`, `testing/synctest`, and `goleak`.

---

### Category 8 — Harness Engineering for AI Agents and Inheritable Architecture (`template-golang` → `template-<techno>-golang`)

#### 8.1 Layered Silent-on-Success Gates

Every line of unnecessary output consumes an AI agent's context window. The `template-golang` harness splits checks into fast, composable layers. Each gate prints targeted diagnostics only on failure, and writes SARIF or JSON files only when CI sets `VERIFY_SARIF_DIR`:

| Gate | Target Latency | Tools Run | Agent / CI Usage |
| :--- | :--- | :--- | :--- |
| **`--lint`** | < 10 s | `gofumpt`/`gci` check (`golangci-lint fmt --diff`), `go mod tidy` / `go.sum` drift check, `golangci-lint run` (v2), `deadcode` (adapted to `project_type`) | Fast loop after each edit |
| **`--unit`** | < 30 s | `CGO_ENABLED=1 go test -mod=readonly -race -shuffle=on -count=1 -covermode=atomic ./...` (includes `synctest`, `rapid`, `goleak`, `Fuzz*` regression corpus) + coverage floor check | Functional and concurrency check |
| **`--security`** | < 45 s | `govulncheck`, `osv-scanner` v2, `nilaway`, `betterleaks`, `trivy fs`, `conftest` (Rego policies), optional SARIF export | Security check before commit or PR |
| **`--fuzz`** | 30–120 s | `go test -fuzz=^Fuzz -fuzztime=...` on every package with `Fuzz*` targets | Periodic or pre-release gate |
| **`--mutation`** | 30–180 s | `gremlins unleash --diff origin/main` (optional if installed) | Assertion quality check on PR |
| **`--all`** | Full | Runs `--lint` → `--unit` → `--security` (and checks the static `CGO_ENABLED=0` build) | Final check before delivery |

#### 8.2 Concrete `.agents/stack-golang.md` Rules and Common LLM Pitfalls in Go

The `.agents/stack-golang.md` file installed by `template-golang` must state these 12 rules explicitly to prevent the most common AI agent mistakes in Go:

1. **Ignored or unwrapped errors**: Never ignore a returned `error`, including `defer f.Close()` on files opened for writing. Always wrap errors with `fmt.Errorf("context: %w", err)` and inspect them with `errors.Is`, `errors.AsType[T]` (Go 1.26), or `errors.As`.
2. **`defer` inside a `for` loop**: Never place `defer` inside a loop because resources stack up until the outer function exits. Extract the loop body into a helper function.
3. **`context.Context` propagation**: Pass `ctx context.Context` as the first parameter of every network, I/O, or subprocess call. Never create `context.Background()` in the middle of a request flow. Use `t.Context()` in tests.
4. **Goroutine leaks**: Give every spawned goroutine an explicit stop condition tied to `ctx.Done()`. Synchronize goroutines with `sync.WaitGroup.Go` (Go 1.25+) or `golang.org/x/sync/errgroup`, and check them with `goleak.VerifyTestMain(m)`.
5. **Slice aliasing with `append`**: A sub-slice shares its backing array. Use a three-index slice `s[low:high:high]`, `slices.Clip(s)`, or `slices.Clone(s)` before you expose a slice or call `append`.
6. **Data races on maps**: Go maps are not safe for concurrent writes and crash with `fatal error: concurrent map writes`. Protect maps with `sync.RWMutex` or confine them to one owner goroutine, and always test with `-race`.
7. **Missing HTTP timeouts**: **Block** `http.DefaultClient`, `http.Get(...)`, and `http.ListenAndServe(...)` with `forbidigo` and `gosec`. Always construct `&http.Client{Timeout: ...}` and `&http.Server{ReadHeaderTimeout: ..., ReadTimeout: ..., WriteTimeout: ..., IdleTimeout: ...}`.
8. **`//nolint` abuse**: `nolintlint` (`require-specific: true`, `require-explanation: true`) rejects any `//nolint` without a named linter and a technical reason. Never add `//nolint` to bypass a test or security bug.
9. **`golangci-lint` v1 config hallucinations**: LLMs often generate deprecated v1 keys (`linters-settings:`, `issues.exclude-rules:`, `--out-format`). `.golangci.yml` must use **only the `version: "2"` schema** (`linters.settings:`, `linters.exclusions.rules:`, `formatters:`, `--output.sarif.path`).
10. **File path traversal**: Use `os.OpenRoot(dir)` and `os.Root` (Go 1.24+) for every file access built from external input instead of ad-hoc `filepath.Join` checks.
11. **`go.mod` pollution from CLI tools**: Never run `go get -tool` in the root `go.mod` of a Nix-managed repository. Keep dev tools in `nix/parts/golang.nix` (or in `tools/go.mod` with `-modfile=tools/go.mod` if needed).
12. **`CGO_ENABLED` confusion between test and build**: Use `CGO_ENABLED=1` for `go test -race` and `CGO_ENABLED=0` for static `go build`.

#### 8.3 Exact Copier Inheritance Mechanisms (`template-base` → `template-golang` → `template-<techno>-golang`)

To keep `copier update` clean and conflict-free, `template-golang` uses four deterministic extension mechanisms:

1. **Composable Nix module (`nix/parts/golang.nix`)**:
   - Uses `flake-parts` to export a `golang` submodule with options that child templates can override (`golang.goPackage`, `golang.extraDevPackages`, `golang.extraLdflags`, `golang.subPackages`).
   - Registers `gofumpt` in `treefmt-nix` and builds the binary with `buildGoModule` when `project_type != "library"`.
   - A `template-grpc-golang` child simply adds `nix/parts/grpc.nix` with `pkgs.buf`, `pkgs.protobuf`, and `pkgs.protoc-gen-go` without editing `nix/parts/golang.nix`.

2. **Drop-in script chain (`scripts/verify.d/`)**:
   - `template-base` supplies the `scripts/verify.sh` router. It runs executable scripts in `scripts/verify.d/` in lexicographic order and forwards flags (`--lint`, `--unit`, `--security`, `--fuzz`, `--all`).
   - `template-golang` installs `scripts/verify.d/20-golang.sh`.
   - A child template adds its own numbered scripts (`scripts/verify.d/25-grpc-buf.sh`, `scripts/verify.d/35-gin-openapi.sh`, `scripts/verify.d/60-integration-testcontainers.sh`) without ever editing `20-golang.sh`.

3. **Extensible Rego policies (`policy/`)**:
   - `template-golang` supplies `policy/golang/gomod.rego` and `policy/golang/containerfile.rego` (when `project_type == "service"`).
   - Each child template adds its own subdirectory (`policy/k8s/`, `policy/grpc/`), which `conftest test -p policy/` loads automatically.

4. **Standard layout and `project_type: cli | library | service` matrix**:

| Aspect | `project_type: library` | `project_type: cli` | `project_type: service` |
| :--- | :--- | :--- | :--- |
| **Directory layout** | Exported packages at root (or public subpackages) + `internal/` | `cmd/<app>/main.go` + `internal/` (no `pkg/` by default) | `cmd/<service>/main.go` + `internal/{domain,app,adapters,config}/` |
| **Test dependencies** | Zero external dependencies preferred (`testing` + `rapid` + `goleak`) | `testing` / `testify` + `rapid` + `goleak` | `testing` / `testify` + `rapid` + `goleak` + `synctest` |
| **Nix build (`packages.default`)** | Not applicable (covered by `checks`) | Static `buildGoModule` (`CGO_ENABLED=0`, `-trimpath`, `-buildmode=pie`) | Static `buildGoModule` + distroless/scratch OCI image |
| **`deadcode` check** | `deadcode -test ./...` (warning only on public API) | `deadcode ./...` (**blocking**) | `deadcode ./...` (**blocking**) |
| **`forbidigo`** | Blocks `fmt.Print*` and `log.Print*` | Lets code write explicitly to an injected `io.Writer` (`stdout`/`stderr`), blocks global `fmt.Print*` | Blocks `fmt.Print*`, `log.Print*`, `http.DefaultClient`, `http.ListenAndServe` |
| **`.golangci.yml` v2 extension** | Copier Jinja block or controlled child override | Same | Child templates add rules such as `protogetter` (gRPC), `rowserrcheck`/`sqlclosecheck` (SQL), and layered `depguard` rules |

> **Note on `pkg/`**: In modern Go, do not create a `pkg/` directory by default for services or CLIs. Place all code not meant for third-party import inside `internal/` so the Go compiler enforces the boundary. Add a public package (or `pkg/`) only for explicitly shared contracts.

---

## 3. Summary Comparison Matrix

| Tool | Category | Maturity | Auto-fix | SARIF | Nixpkgs | Cost / License | `template-golang` Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`go` (1.24–1.26) & `go vet`** | Build / Compiler | Very high | Yes (`go fix` 1.26) | No | `pkgs.go` | Free / BSD-3 | **Mandatory** |
| **`gofumpt`** | Formatting | Very high | Yes | No | `pkgs.gofumpt` | Free / BSD-3 | **Mandatory** (`treefmt` + `golangci-lint fmt`) |
| **`gci`** | Import formatting | High | Yes | No | `pkgs.gci` | Free / MIT | **Mandatory** (`golangci-lint fmt`) |
| **`treefmt-nix`** | Format orchestration | Very high | Yes | No | Flake `numtide/treefmt-nix` | Free / MIT | **Mandatory** (inherited from `template-base`) |
| **`buildGoModule`** | Nix build | Very high | No | No | Native Nixpkgs | Free / MIT | **Mandatory** (`cli` / `service`) |
| **`gomod2nix`** | Nix build | Medium+ | No | No | Flake `nix-community/gomod2nix` | Free / MIT | **Optional** (complex monorepos) |
| **`golangci-lint` v2** | Meta-linter | Very high | Yes (`--fix`, `fmt`) | Yes (`--output.sarif.path`) | `pkgs.golangci-lint` | Free / GPL-3 | **Mandatory** (`--lint` gate) |
| **`gopls`** | LSP / Modernize | Very high | Yes (`modernize`) | No | `pkgs.gopls` | Free / BSD-3 | **Mandatory** (`devShell`) |
| **`staticcheck`** | Static analysis | Very high | No | No (through gcl) | `pkgs.go-tools` | Free / MIT | **Mandatory** (in `golangci-lint` v2) |
| **`nilaway`** | Static analysis (nil) | High | No | No (text/JSON) | `pkgs.nilaway` | Free / Apache-2.0 | **Recommended** (`--security` / `--lint` gate) |
| **`deadcode`** | Dead code (RTA) | High | No | No | `pkgs.gotools` | Free / BSD-3 | **Mandatory** (`cli` / `service`) |
| **`depguard`** | Architecture | High | No | Yes (through gcl) | Included in `golangci-lint` | Free / MIT | **Mandatory** (import rules) |
| **`go-arch-lint`** | DDD/Hex architecture | Medium+ | No | No | **Missing** (`buildGoModule` overlay) | Free / MIT | **Optional** (complex child templates) |
| **`fieldalignment`** | Memory optimization | Medium+ | Yes (`-fix`) | No | `pkgs.gotools` (analyzer) | Free / BSD-3 | **Outside gate** (on-demand profiling) |
| **`gosec`** | SAST + Taint (G7xx) | Very high | No | Yes (`-fmt sarif`) | `pkgs.gosec` | Free / Apache-2.0 | **Mandatory** (in `golangci-lint` + SARIF) |
| **`govulncheck`** | Reachability SCA | Very high | No | Yes (`-format=sarif`) | `pkgs.govulncheck` | Free / BSD-3 | **Mandatory** (`--security` gate) |
| **`osv-scanner` v2** | Multi-ecosystem SCA | High | No | Yes (`--format sarif`) | `pkgs.osv-scanner` | Free / Apache-2.0 | **Mandatory** (`--security` gate) |
| **`Trivy`** | SCA / SBOM / Binaries | Very high | No | Yes (`--format sarif`) | `pkgs.trivy` | Free / Apache-2.0 | **Mandatory** (CycloneDX SBOM + FS/OCI) |
| **`betterleaks`** | Secrets | High | No | Yes / JSON | `pkgs.betterleaks` | Free / MIT | **Mandatory** (inherited from `template-base`) |
| **`OPA / Conftest`** | Policy-as-Code | Very high | No | Yes (JSON/TAP) | `pkgs.conftest` | Free / Apache-2.0 | **Mandatory** (extensible `policy/`) |
| **`Semgrep`** | Custom SAST rules | Very high | Yes (limited) | Yes (`--sarif`) | `pkgs.semgrep` | LGPL-2.1 (CE) / Pro | **Optional** (child domain rules) |
| **`CodeQL`** | Interproc. taint SAST | Very high | No | Yes (native) | No (GitHub CI) | Free OSS / GHAS | **CI only** (outside agent loop) |
| **`go test -race` + `synctest`** | Dynamic / Concurrency | Very high | No | No | `pkgs.go` + `stdenv.cc` | Free / BSD-3 | **Mandatory** (`--unit` gate) |
| **`goleak`** | Goroutine leaks | Very high | No | No | Go module (`go.mod`) | Free / MIT | **Mandatory** (package tests) |
| **`mockery` v3** | Mocking | High | Generator | No | `pkgs.go-mockery` | Free / BSD-3 | **Recommended** (when generating mocks) |
| **`mockgen` (`uber/mock`)** | Mocking | Very high | Generator | No | `pkgs.mockgen` | Free / Apache-2.0 | **Alternative** to `mockery` |
| **`testcontainers-go`** | Integration | Very high | No | No | Go module + Docker/Podman | Free / MIT | **Child templates** (`//go:build integration`) |
| **`go test -fuzz`** | Native fuzzing | Very high | Auto corpus | No | `pkgs.go` | Free / BSD-3 | **Mandatory** (parsers/inputs) |
| **`pgregory.net/rapid`** | PBT + Stateful MBT | High | No | No | Go module (`go.mod`) | Free / MPL-2.0 | **Recommended** (domain invariants) |
| **`gremlins`** | Mutation testing | Medium+ (`0.x`) | No | No (JSON) | **Missing** (`buildGoModule` overlay) | Free / Apache-2.0 | **Recommended** (`--mutation` gate on PR) |
| **`ooze`** | Mutation testing | Medium+ | No | No | Go module (`go.mod`) | Free / MIT | **Light alternative** (`library`) |
| **`sasha-s/go-deadlock`** | Runtime deadlock | High | No | No | Go module (`go.mod`) | Free / Apache-2.0 | **Optional** (multi-lock code) |
| **`Gobra` / `FizzBee`** | Formal verification | Specialized | No | No | **Missing** (container/custom) | Free / MPL-2.0 & Apache-2.0 | **Opt-in** (critical protocols) |

---

## 4. Major Blind Spots of the Go Ecosystem in 2026

Even with a full harness, eight structural blind spots remain in Go in 2026. Software design and harness rules must compensate for them:

1. **No null safety or sum types in the type system**: Any interface, pointer, slice, map, or function can be `nil` at runtime. Enums use `iota` with no native compiler exhaustiveness check. `nilaway` and `exhaustive` sharply cut this risk, but cannot remove it completely across reflection, `any` conversions, or shared concurrent state.
2. **Zero-value struct trap**: Go promotes useful zero values, but a partially initialized domain struct (`User{ID: "1"}`) compiles with mandatory fields left zero or `nil`. `exhaustruct` fixes this gap, but adds heavy noise outside domain packages.
3. **No official static deadlock or livelock detector**: The Go compiler does not check lock ordering or channel balance. The runtime deadlock detector triggers only when *all* goroutines in the process block at once. As a result, a partial deadlock in an HTTP server stays silent in production without `goleak`, `go-deadlock`, or `testing/synctest`.
4. **Race Detector blind spot and CGO cost**: `go test -race` finds a data race only if two goroutines access the same memory during a test. Needing `CGO_ENABLED=1` also splits the test environment from `CGO_ENABLED=0` production builds and increases CPU and memory use by 2x to 10x.
5. **`golangci-lint` v1 vs v2 split in LLM training data**: Most public training corpora hold v1 configs (`linters-settings`, `--out-format`, `issues.exclude-rules`). Without an explicit rule in `.agents/stack-golang.md` and schema checks in `--lint`, AI agents often reintroduce invalid v1 keys.
6. **Transitive `go.mod` pollution from `tool` (Go 1.24+)**: Naive `go get -tool` in the root module bloats `go.sum`, mixes build and runtime dependencies, and skews SCA scans. Isolation through Nix or `-modfile=tools/go.mod` is necessary.
7. **Nix friction on `vendorHash` and `go.work`**: `buildGoModule` invalidates its single `vendorHash` on every dependency update and fails when `go.work` exists without `GOWORK=off`. Also, two useful tools (`gremlins`, `go-arch-lint`) are missing from Nixpkgs and need dedicated `buildGoModule` derivations in `nix/parts/golang.nix`.
8. **SAST taint limits with reflection and goroutines**: Taint engines (`gosec` G701–G703, Semgrep CE) can lose track of tainted data across channels, interfaces, reflection (`reflect`, `encoding/json`), or custom helpers. This creates both false negatives and false positives.

---

## 5. Reference Architecture and Concrete Configuration Snippets

### 5.1 `.golangci.yml` Configuration (Checked v2 Schema)

```yaml
# Strict golangci-lint v2 configuration for template-golang.
# Child templates extend linters.enable, linters.settings.depguard, or exclusions.
version: "2"

run:
  timeout: 5m
  tests: true
  relative-path-mode: gomod

output:
  formats:
    text:
      path: stdout
      print-linter-name: true
      print-issued-lines: true
      colors: false
  sort-order:
    - linter
    - file

formatters:
  enable:
    - gofumpt
    - gci
  exclusions:
    generated: lax
    paths:
      - "^vendor/"
      - ".*\\.pb\\.go$"
  settings:
    gofumpt:
      extra-rules: true
    gci:
      custom-order: true
      sections:
        - standard
        - default
        - localmodule

linters:
  # Use an explicit allowlist to prevent unexpected failures on upgrades.
  default: none
  enable:
    # Correctness and error handling.
    - errcheck
    - errorlint
    - govet
    - nilerr
    - nilnil
    - wrapcheck
    # Resource safety and context propagation.
    - bodyclose
    - contextcheck
    - noctx
    - rowserrcheck
    - sqlclosecheck
    # Semantic analysis and modernization.
    - exhaustive
    - gocritic
    - modernize
    - prealloc
    - revive
    - staticcheck
    - unconvert
    - unparam
    # Security SAST (includes G701-G703 taint analysis).
    - gosec
    # Architecture, complexity, and AI harness hygiene.
    - cyclop
    - depguard
    - forbidigo
    - gocognit
    - nolintlint
    # Logging and tests.
    - sloglint
    - testifylint
    - thelper
    - tparallel
    - usetesting

  exclusions:
    generated: lax
    warn-unused: true
    presets:
      - common-false-positives
      - std-error-handling
    paths:
      - "^vendor/"
      - ".*\\.pb\\.go$"
    rules:
      # Relax complexity and error wrapping rules in test files.
      - path: "_test\\.go$"
        linters:
          - cyclop
          - gocognit
          - gosec
          - wrapcheck

  settings:
    cyclop:
      max-complexity: 15
    gocognit:
      min-complexity: 20
    errcheck:
      check-type-assertions: true
      check-blank: true
    govet:
      enable-all: true
      disable:
        # Disable fieldalignment globally to keep logical struct grouping readable.
        - fieldalignment
    exhaustive:
      check:
        - switch
        - map
      default-signifies-exhaustive: false
    nolintlint:
      # Require both the linter name and a short reason for every suppression.
      require-specific: true
      require-explanation: true
      allow-unused: false
    sloglint:
      no-mixed-args: true
      kv-only: false
      context: scope
      static-msg: true
    depguard:
      rules:
        main:
          list-mode: lax
          files:
            - "$all"
          deny:
            - pkg: "io/ioutil"
              desc: "Use io and os packages instead of deprecated io/ioutil."
            - pkg: "github.com/pkg/errors"
              desc: "Use standard library errors and fmt.Errorf with %w."
            - pkg: "math/rand$"
              desc: "Use math/rand/v2 for non-crypto randomness or crypto/rand for security."
    forbidigo:
      analyze-types: true
      forbid:
        - pattern: "^fmt\\.Print.*$"
          msg: "Do not call fmt.Print functions in production code. Use log/slog or an injected io.Writer."
        - pattern: "^http\\.DefaultClient$"
          msg: "Do not use http.DefaultClient because it has no timeout."
        - pattern: "^http\\.ListenAndServe$"
          msg: "Use an explicit http.Server with ReadHeaderTimeout and other timeouts."
    wrapcheck:
      ignore-package-globs:
        - "internal/apperror/*"

issues:
  max-issues-per-linter: 0
  max-same-issues: 0
```

---

### 5.2 Layered Gate Script `scripts/verify.d/20-golang.sh`

```bash
#!/usr/bin/env bash
# Silent-on-success verification gate for Go projects in template-golang.
# Usage: 20-golang.sh [--lint] [--unit] [--security] [--fuzz] [--mutation] [--all]
set -euo pipefail

PROJECT_TYPE="${GO_PROJECT_TYPE:-service}" # cli | library | service
MIN_COVERAGE="${GO_MIN_COVERAGE:-80}"
FUZZ_TIME="${GO_FUZZ_TIME:-15s}"
SARIF_DIR="${VERIFY_SARIF_DIR:-}"
MUTATION_DIFF_REF="${GO_MUTATION_DIFF_REF:-origin/main}"

export GOTOOLCHAIN=local
export GOWORK=off

run_quiet() {
  local label="$1"
  shift
  local log_file
  log_file="$(mktemp)"
  if ! "$@" >"${log_file}" 2>&1; then
    printf '[FAIL] %s\n' "${label}" >&2
    cat "${log_file}" >&2
    rm -f "${log_file}"
    return 1
  fi
  rm -f "${log_file}"
}

gate_lint() {
  # Verify deterministic formatting with gofumpt and gci via golangci-lint v2.
  local fmt_diff
  fmt_diff="$(golangci-lint fmt --diff)"
  if [[ -n "${fmt_diff}" ]]; then
    printf '[FAIL] go-fmt: unformatted files found. Run golangci-lint fmt.\n%s\n' "${fmt_diff}" >&2
    return 1
  fi

  # Run static analysis and optionally write SARIF output for CI ingestion.
  local gcl_args=(run)
  if [[ -n "${SARIF_DIR}" ]]; then
    mkdir -p "${SARIF_DIR}"
    gcl_args+=("--output.sarif.path=${SARIF_DIR}/golangci-lint.sarif")
  fi
  run_quiet "golangci-lint" golangci-lint "${gcl_args[@]}"

  # Detect unreachable functions in executables; scan with tests for libraries.
  if [[ "${PROJECT_TYPE}" == "library" ]]; then
    run_quiet "deadcode (library)" deadcode -test ./...
  else
    local dead_out
    dead_out="$(deadcode ./...)"
    if [[ -n "${dead_out}" ]]; then
      printf '[FAIL] deadcode: unreachable functions found.\n%s\n' "${dead_out}" >&2
      return 1
    fi
  fi
}

gate_unit() {
  local cov_file
  cov_file="$(mktemp)"
  trap 'rm -f "${cov_file}"' RETURN

  # Enable CGO for the Go race detector and enforce shuffled, uncached tests.
  run_quiet "go test -race" env CGO_ENABLED=1 go test \
    -mod=readonly \
    -race \
    -shuffle=on \
    -count=1 \
    -timeout=5m \
    -covermode=atomic \
    -coverprofile="${cov_file}" \
    ./...

  # Enforce the minimum total statement coverage threshold.
  local total_cov
  total_cov="$(go tool cover -func="${cov_file}" | awk '/^total:/ {gsub(/%/, "", $3); print $3}')"
  if awk -v cov="${total_cov}" -v min="${MIN_COVERAGE}" 'BEGIN { exit !(cov + 0 < min + 0) }'; then
    printf '[FAIL] go-coverage: total coverage %s%% is below minimum %s%%.\n' "${total_cov}" "${MIN_COVERAGE}" >&2
    return 1
  fi
}

gate_security() {
  # Run interprocedural nil-dereference analysis.
  run_quiet "nilaway" nilaway ./...

  # Run official reachability-aware Go vulnerability scanner.
  if [[ -n "${SARIF_DIR}" ]]; then
    mkdir -p "${SARIF_DIR}"
    run_quiet "govulncheck (sarif)" bash -c \
      "govulncheck -format=sarif ./... > '${SARIF_DIR}/govulncheck.sarif'"
    run_quiet "osv-scanner (sarif)" osv-scanner scan source \
      --format sarif \
      --output-file "${SARIF_DIR}/osv-scanner.sarif" \
      .
    run_quiet "trivy (sarif)" trivy fs \
      --format sarif \
      --output "${SARIF_DIR}/trivy.sarif" \
      --exit-code 1 \
      --severity HIGH,CRITICAL \
      .
    run_quiet "trivy (cyclonedx sbom)" trivy fs \
      --format cyclonedx \
      --output "${SARIF_DIR}/sbom.cdx.json" \
      .
  else
    run_quiet "govulncheck" govulncheck ./...
    run_quiet "osv-scanner" osv-scanner scan source .
    run_quiet "trivy fs" trivy fs --exit-code 1 --severity HIGH,CRITICAL .
  fi

  # Validate secrets and Rego policies when policy files exist.
  run_quiet "betterleaks" betterleaks dir .
  if [[ -d policy/golang ]]; then
    run_quiet "conftest (go.mod)" bash -c \
      "go list -m -json all | jq -s '.' | conftest test --parser json -p policy/golang -"
  fi
}

gate_fuzz() {
  # Run bounded fuzzing for every package that declares Fuzz* targets.
  local pkg
  while IFS= read -r pkg; do
    run_quiet "go test -fuzz (${pkg})" env CGO_ENABLED=1 go test \
      -mod=readonly \
      -fuzz=^Fuzz \
      -fuzztime="${FUZZ_TIME}" \
      -fuzzminimizetime=5s \
      "${pkg}"
  done < <(go list -f '{{if .TestGoFiles}}{{.ImportPath}}{{end}}' ./... | while read -r p; do
    if go test -list '^Fuzz' "${p}" 2>/dev/null | grep -q '^Fuzz'; then
      printf '%s\n' "${p}"
    fi
  done)
}

gate_mutation() {
  if ! command -v gremlins >/dev/null 2>&1; then
    printf '[SKIP] gremlins is not installed in PATH.\n' >&2
    return 0
  fi
  run_quiet "gremlins" gremlins unleash --diff "${MUTATION_DIFF_REF}"
}

gate_build() {
  # Verify reproducible static compilation for non-library projects.
  if [[ "${PROJECT_TYPE}" != "library" ]]; then
    run_quiet "go build (static pie)" env CGO_ENABLED=0 go build \
      -mod=readonly \
      -trimpath \
      -buildmode=pie \
      -buildvcs=false \
      -ldflags="-s -w" \
      ./...
  else
    run_quiet "go build (library)" env CGO_ENABLED=0 go build -mod=readonly ./...
  fi
}

if [[ $# -eq 0 ]]; then
  set -- --all
fi

for arg in "$@"; do
  case "${arg}" in
    --lint) gate_lint ;;
    --unit) gate_unit ;;
    --security) gate_security ;;
    --fuzz) gate_fuzz ;;
    --mutation) gate_mutation ;;
    --all)
      gate_lint
      gate_unit
      gate_build
      gate_security
      ;;
    *)
      printf '[FAIL] Unknown flag: %s\n' "${arg}" >&2
      exit 2
      ;;
  esac
done
```

---

### 5.3 Inheritable Nix Module `nix/parts/golang.nix` (`flake-parts` + `treefmt-nix`)

```nix
# Composable flake-parts module for Go projects in template-golang.
# Child templates add tools through golang.extraDevPackages without editing this file.
{ lib, ... }:
{
  perSystem =
    { pkgs, config, ... }:
    let
      goPkg = pkgs.go;

      # Package gremlins locally because it is not in Nixpkgs.
      gremlins = pkgs.buildGoModule rec {
        pname = "gremlins";
        version = "0.6.0";
        src = pkgs.fetchFromGitHub {
          owner = "go-gremlins";
          repo = "gremlins";
          rev = "v${version}";
          hash = lib.fakeHash; # Replace with the exact SRI hash in template lock.
        };
        vendorHash = lib.fakeHash; # Replace with the exact SRI hash in template lock.
        subPackages = [ "cmd/gremlins" ];
        doCheck = false;
      };
    in
    {
      # Configure project-wide formatting through treefmt-nix.
      treefmt.config = {
        programs.gofumpt.enable = true;
      };

      # Expose reproducible static binary build for CLI and service projects.
      packages.default = pkgs.buildGoModule {
        pname = "example-app";
        version = "0.1.0";
        src = lib.cleanSource ../../.;
        vendorHash = null; # Replace with SRI hash when external modules exist.

        env = {
          CGO_ENABLED = 0;
          GOWORK = "off";
        };

        ldflags = [
          "-s"
          "-w"
        ];

        buildFlags = [
          "-trimpath"
          "-buildmode=pie"
          "-buildvcs=false"
        ];
      };

      # Provide pinned Go toolchain, linters, SAST/SCA scanners, and C compiler for -race.
      devShells.golang = pkgs.mkShell {
        packages =
          with pkgs;
          [
            goPkg
            gopls
            gotools # Provides deadcode, goimports, stringer.
            golangci-lint # v2 meta-linter and formatter.
            gofumpt
            gci
            nilaway
            govulncheck
            gosec
            osv-scanner
            trivy
            betterleaks
            conftest
            jq
            go-mockery
            mockgen
            # gremlins # Enable once SRI hashes are pinned.
          ]
          ++ [ config.treefmt.build.wrapper ];

        # Keep Go toolchain strictly pinned to Nix and disable workspace drift.
        GOTOOLCHAIN = "local";
        GOWORK = "off";
      };
    };
}
```

---

### 5.4 Combined Test Example: `rapid` PBT (Stateless + Stateful) + `Fuzz*` + `testing/synctest` + `goleak`

```go
package cache_test

import (
	"context"
	"testing"
	"testing/synctest"
	"time"

	"go.uber.org/goleak"
	"pgregory.net/rapid"
)

// Verify that no test in this package leaks a goroutine.
func TestMain(m *testing.M) {
	goleak.VerifyTestMain(m)
}

// TTLCache represents a bounded in-memory key-value cache under test.
type TTLCache interface {
	Set(key, val string, ttl time.Duration)
	Get(key string) (string, bool)
	Delete(key string)
	StartJanitor(ctx context.Context, interval time.Duration)
}

// TestTTLCacheExpiration uses a virtual clock bubble to test expiration with zero flakiness.
func TestTTLCacheExpiration(t *testing.T) {
	t.Parallel()

	synctest.Test(t, func(t *testing.T) {
		ctx, cancel := context.WithCancel(t.Context())
		defer cancel()

		c := newTestCache()
		c.StartJanitor(ctx, 50*time.Millisecond)
		c.Set("token", "secret-v1", 100*time.Millisecond)

		// Advance virtual time before expiration.
		time.Sleep(90 * time.Millisecond)
		synctest.Wait()
		if val, ok := c.Get("token"); !ok || val != "secret-v1" {
			t.Fatalf("got (%q, %v), want (%q, true)", val, ok, "secret-v1")
		}

		// Advance virtual time past expiration and janitor tick.
		time.Sleep(60 * time.Millisecond)
		synctest.Wait()
		if _, ok := c.Get("token"); ok {
			t.Fatal("expected expired entry to be evicted")
		}
	})
}

// cacheModel compares TTLCache transitions against a plain Go map model.
type cacheModel struct {
	sut   TTLCache
	model map[string]string
}

func (m *cacheModel) Set(t *rapid.T) {
	k := rapid.StringMatching(`[a-z]{1,4}`).Draw(t, "key")
	v := rapid.String().Draw(t, "val")
	m.sut.Set(k, v, time.Hour)
	m.model[k] = v
}

func (m *cacheModel) Delete(t *rapid.T) {
	k := rapid.StringMatching(`[a-z]{1,4}`).Draw(t, "key")
	m.sut.Delete(k)
	delete(m.model, k)
}

// Check verifies that the system under test matches the reference map after each action.
func (m *cacheModel) Check(t *rapid.T) {
	for k, want := range m.model {
		got, ok := m.sut.Get(k)
		if !ok || got != want {
			t.Fatalf("key %q: got (%q, %v), want (%q, true)", k, got, ok, want)
		}
	}
}

func TestTTLCacheStateMachine(t *testing.T) {
	t.Parallel()

	t.Run("stateful-invariants", rapid.MakeCheck(func(t *rapid.T) {
		sm := &cacheModel{
			sut:   newTestCache(),
			model: make(map[string]string),
		}
		t.Repeat(rapid.StateMachineActions(sm))
	}))
}

// FuzzParseKey validates that untrusted input never triggers a panic during parsing.
func FuzzParseKey(f *testing.F) {
	f.Add("tenant:user:123")
	f.Add("")
	f.Add("\x00\xff:::")

	f.Fuzz(func(t *testing.T, raw string) {
		parsed, err := parseKey(raw)
		if err != nil {
			return
		}
		// Enforce round-trip invariant for valid keys.
		again, err := parseKey(parsed.String())
		if err != nil || again != parsed {
			t.Fatalf("round-trip mismatch for %q: got %v (err=%v), want %v", raw, again, err, parsed)
		}
	})
}
```
