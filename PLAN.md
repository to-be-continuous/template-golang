# Plan d'implémentation — `template-golang`

> Basé sur l'état de l'art [docs/STATE_OF_THE_ART.md](docs/STATE_OF_THE_ART.md), sur le socle de *harness engineering* (`template-base`) et sur les conventions établies par `template-ansible` et `nix-template`.

## 1. Objectif et contrat d'héritage (3 couches)

`template-golang` est un template Copier strict pour tout projet **Go moderne (Go 1.26 / 1.27)** (`cli`, `library`, ou `service`) :

- **Hérite de `template-base`** par superposition Copier sans submodule et avec **zéro conflit de fichiers**.
- **Est héritable par des templates spécialisés** (`template-gin-golang`, `template-grpc-golang`, `template-k8s-golang`) via des points d'extension additifs dédiés.

| Couche | Fichier de réponses Copier | Rôle |
|---|---|---|
| 1. `template-base` | `.copier-answers.yml` | Harness générique (AGENTS, hooks, worktrees, `verify.sh`) |
| 2. `template-golang` | `.copier-answers.golang.yml` | Go Nix `flake-parts`, `golangci-lint` v2, `nilaway`, `deadcode`, `govulncheck`, `osv-scanner`, fuzz/PBT |
| 3. `template-<techno>-golang` | `.copier-answers.<techno>-golang.yml` | Extensions framework (gRPC/Buf, Gin/HTTP, Operator SDK, Testcontainers, politiques dédiées) |

### Mécanismes d'héritabilité garantis
1. **Nix `flake-parts` modulaire (`nix/parts/`)** : `flake.nix` charge automatiquement `nix/parts/*.nix` (`00-harness.nix`, `10-golang.nix`, puis `20-<techno>.nix` ajoutant `buf`, `protoc`, `sqlc`, etc.). `10-golang.nix` verrouille `GOTOOLCHAIN=local` et `GOWORK=off` et évite de polluer `go.mod` racine avec des outils CLI (`go get -tool`).
2. **Hooks de vérification additifs (`scripts/verify.d/{lint,unit,security,deep}/*.sh`)** et **politiques extensibles (`policy/*.rego`, `policy/semgrep-*.yml`)**.
3. **Architecture Go propre (`internal/` + `cmd/` conditionnel)** : pas de `pkg/` par défaut ; un enfant `service` ou `grpc` étend `internal/` et `cmd/` sans collision.
4. **Règles agent & ignore sans collision** : `.agents/stack-golang.md` (verrouillant notamment le schéma `golangci-lint` v2 contre les hallucinations v1) et `.gitignore.d/10-golang.ignore` (synchronisé dans `.git/info/exclude`).
5. **Option `include_starter_code`** (`bool`, défaut `true`) : permet à un template enfant de poser son propre squelette applicatif (`cmd/`, `internal/`) sans écrasement.

## 2. Variables Copier (`copier.yml`)

- `_subdirectory: template`
- `_templates_suffix: .jinja`
- `_answers_file: .copier-answers.golang.yml`
- `project_type`: `cli` | `library` | `service` (défaut `cli`)
- `project_name`: `str` validé `^[a-z][a-z0-9_-]*$`
- `module_path`: `str` (ex. `github.com/to-be-continuous/{{ project_name }}`)
- `project_description`: `str`
- `author`: `str` (défaut `Pythonpoison48`)
- `license`: `str` (défaut `MIT`)
- `default_branch`: `str` (défaut `main`)
- `min_coverage`: `int` (défaut `85`)
- `include_starter_code`: `bool` (défaut `true`)
- `ci_provider`: `both` | `github` | `gitlab` | `none` (défaut `both`)
- `binary_cache`: `cachix` | `attic` | `harmonia` | `niks3` | `none` (défaut `cachix`)

## 3. Arborescence du dépôt et des fichiers générés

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
    ├── .golangci.yml.jinja                       (schéma v2 strict : version: "2")
    ├── .yamllint.yml
    ├── LICENSE.jinja
    ├── README.md.jinja
    ├── go.mod.jinja
    ├── statix.toml
    ├── flake.nix.jinja
    ├── nix/parts/
    │   ├── 00-harness.nix
    │   └── 10-golang.nix.jinja
    ├── cmd/{{ project_name }}/main.go.jinja      (si include_starter_code && cli|service)
    ├── internal/core/                            (si include_starter_code && cli|service)
    │   ├── core.go.jinja
    │   ├── core_test.go.jinja                    (unit + rapid PBT + Fuzz + synctest/goleak)
    ├── core.go.jinja + core_test.go.jinja        (si include_starter_code && library)
    ├── policy/
    │   ├── golang.rego.jinja
    │   └── semgrep-golang.yml
    ├── scripts/
    │   ├── check-coverage.sh.jinja
    │   ├── check-nixf.sh
    │   ├── verify-golang.sh.jinja
    │   └── verify.d/{lint,unit,security,deep}/.gitkeep
    ├── .github/                                  (si ci_provider in [github, both])
    │   ├── zizmor.yml
    │   ├── actions/setup-nix-golang/action.yml.jinja
    │   └── workflows/{ci,lint,unit,security,deep}-golang.yml.jinja
    └── .gitlab-ci.yml + .gitlab/ci/golang-*.yml  (si ci_provider in [gitlab, both])
```

## 4. Couches de *quality gates* (`./scripts/verify-golang.sh`)

Toutes les portes appliquent la règle du **succès silencieux**, `NIX_ABORT_ON_WARN=true`, `GOTOOLCHAIN=local` et `GOWORK=off`.

1. **`--lint`** :
   - Socle Nix/Shell/YAML/CI (`nix fmt -- --fail-on-change` incluant `gofumpt`, `nixfmt --strict`, `shfmt`, `taplo`; `statix`, `deadnix --fail`, `check-nixf.sh`, `flake-checker`, `shellcheck --severity=style`, `yamllint -s`, `betterleaks dir . --redact`, `gitlab-ci` schema, `actionlint`, `zizmor --persona=pedantic`).
   - Statique Go : `go vet ./...`, `golangci-lint run` (schéma v2 strict : `errcheck`, `errorlint`, `wrapcheck`, `staticcheck`, `revive`, `gocritic`, `gosec`, `bodyclose`, `noctx`, `contextcheck`, `nilerr`, `nilnil`, `exhaustive`, `modernize`, `depguard`, `forbidigo`, `nolintlint` avec `require-specific` et `require-explanation`, `cyclop`, `gocognit`, `sloglint`, `usetesting`), `nilaway ./...`, `deadcode ./...` (`-test` en mode `library`).
   - Hooks `scripts/verify.d/lint/*.sh`.
2. **`--unit`** :
   - `CGO_ENABLED=1 go test -mod=readonly -race -shuffle=on -count=1 -covermode=atomic -coverprofile=coverage.out ./...` (inclut tests unitaires, `testing/synctest`, rejeu du corpus `Fuzz*`, tests PBT et détection de fuites de goroutines).
   - Contrôle du seuil de couverture (`scripts/check-coverage.sh` ≥ `min_coverage` %).
   - Vérification du build reproductible durci (`CGO_ENABLED=0 go build -mod=readonly -trimpath -buildvcs=false -buildmode=pie -ldflags="-s -w" ./...` pour `cli`/`service`, `go build ./...` pour `library`).
   - Hooks `scripts/verify.d/unit/*.sh`.
3. **`--security`** :
   - `gosec -fmt sarif -out gosec.sarif ./...` (SAST Go).
   - `govulncheck ./...` (audit CVE par graphe d'appels officiel).
   - `osv-scanner scan source --format sarif --output osv.sarif .` (si lockfile/deps présents ou offline-safe selon disponibilité réseau).
   - `semgrep` sur `policy/semgrep-*.yml`.
   - `conftest test --policy policy` sur JSON `go list -m -json all` (vérifie absence de `replace` locaux interdits, version Go minimale, licences/modules).
   - `trivy fs` : génération SBOM CycloneDX (`sbom-golang.cdx.json`) + scan vulnérabilités/secrets/misconfig.
   - Hooks `scripts/verify.d/security/*.sh`.
4. **`--deep`** (alias `--fuzz`) :
   - Campagne bornée de fuzzing natif sur toutes les cibles `Fuzz*` (`go test -run=^$ -fuzz=. -fuzztime=5s` par package contenant un fuzzer).
   - Vérification `staticcheck -checks=all ./...`.
   - Hooks `scripts/verify.d/deep/*.sh`.
5. **`--all`** : exécute `--lint`, `--unit`, `--security`, `--deep`.

## 5. Paquets Nix vérifiés (`nixos-unstable`)

- `00-harness.nix` : socle commun (18 outils vérifiés).
- `10-golang.nix` : `go`, `gopls`, `golangci-lint` (v2.16.0), `gofumpt`, `gci`, `gotools` (`deadcode`), `go-tools` (`staticcheck`), `nilaway`, `govulncheck`, `gosec`, `osv-scanner`, `gcc` (requis pour `CGO_ENABLED=1 go test -race`).
- `treefmt` : `programs.nixfmt` (`strict = true`), `programs.shfmt`, `programs.taplo`, `programs.gofumpt`.

## 6. Plan de tests et validation (`tests/test_template.py`)

1. Rendu `cli` (`ci_provider=both`) et vérification de `cmd/`, `internal/core/`, `.golangci.yml` v2.
2. Rendu `library` (`ci_provider=none`) et vérification de l'absence de `cmd/`.
3. Rendu `service` (`ci_provider=gitlab`) et rendu `include_starter_code=false`.
4. **Test de superposition 2 couches** (`template-base` + `template-golang`, zéro conflit).
5. **Test d'héritage 3 couches** : ajout simulé d'un enfant (`nix/parts/20-grpc.nix`, `scripts/verify.d/lint/50-grpc.sh`, `policy/grpc.rego`, `.agents/stack-grpc.md`, `.gitignore.d/20-grpc.ignore`) + exécution réelle `nix flake update`, `nix flake check`, `./scripts/verify-golang.sh --lint`, `--unit`, `--security`, `--deep`.
