# État de l'art 2025–2026 : Qualité, sécurité et *Harness Engineering* pour Go (`template-golang`)

> **Portée** : Analyse technique de référence pour concevoir un gabarit Copier héritable (`template-golang`) destiné aux services, outils CLI et bibliothèques écrits en Go moderne (Go 1.23 à 1.26). Ce gabarit surcharge `template-base` et sert de socle aux gabarits spécialisés (`template-gin-golang`, `template-grpc-golang`, `template-k8s-golang`).
>
> **Conventions** : Rédaction française conforme à la norme ISO 24495-1:2023 (langage clair, actif et structuré). Commentaires et extraits de code anglais conformes à ASD-STE100.

---

## 1. Synthèse exécutive

### 1.1 Maturité par discipline en 2026

En 2026, l'écosystème Go combine une chaîne d'outils officielle très cohérente (`go test`, `go vet`, `go fix`, `govulncheck`, `deadcode`, `fuzzing` natif) avec des analyseurs communautaires matures (`golangci-lint` v2, `nilaway`, `gosec`, `rapid`, `goleak`, `gremlins`). Plusieurs zones restent toutefois exigeantes pour un harnais d'agents IA : absence de sûreté *null* dans le système de types, coût du détecteur de courses de données (`-race` impose CGO), pollution transitive de `go.mod` par les outils CLI et fracture de configuration entre `golangci-lint` v1 et v2.

| Discipline | Maturité (2026) | Outils pivots | Niveau d'intégration dans `template-golang` |
| :--- | :--- | :--- | :--- |
| **Build, dépendances et formatage** | **Très élevée** | `go.mod`/`go.sum`, `gofumpt`, `gci`, `treefmt-nix`, `buildGoModule` | **Bloquant** (gate `--lint` et build Nix) |
| **Compilateur, `go vet` et méta-linting** | **Très élevée** | `go vet`, `golangci-lint` v2 (`version: "2"`), `modernize`, `go fix` | **Bloquant** (gate `--lint`) |
| **Analyse statique avancée et architecture** | **Élevée** | `nilaway`, `deadcode`, `depguard`, `go-arch-lint` | **Bloquant** (`deadcode`, `depguard`) / **Recommandé** (`nilaway`) |
| **Sécurité SAST, SCA, Secrets et Supply Chain** | **Très élevée** | `gosec` (taint G7xx), `govulncheck`, `osv-scanner` v2, `trivy`, `betterleaks`, `conftest` | **Bloquant** (gate `--security`, export SARIF) |
| **Tests dynamiques, concurrence et couverture** | **Très élevée** | `go test -race -shuffle=on`, `testing/synctest`, `goleak`, `mockery` v3 / `mockgen` | **Bloquant** (gate `--unit`) |
| **Fuzzing, PBT et Mutation Testing** | **Élevée** (Fuzz/PBT) / **Moyenne+** (Mutation) | `go test -fuzz`, `pgregory.net/rapid`, `gremlins` (`--diff`), `ooze` | **Bloquant** (corpus de régression fuzz + PBT) / **Optionnel PR** (mutation) |
| **Vérification formelle et recherche** | **Spécialisée** | `Gobra` (ETH Zurich), `FizzBee`, `go-deadlock`, `GCatch`/`GoAT` | **Opt-in** (composants critiques et systèmes distribués) |
| **Harness Engineering & héritabilité Copier** | **Émergente et stratégique** | `nix/parts/golang.nix`, `scripts/verify.d/`, `.agents/stack-golang.md` | **Structurant** (architecture du gabarit) |

### 1.2 Ruptures structurantes 2025–2026

Quatre évolutions majeures redéfinissent les bonnes pratiques d'un gabarit Go en 2026 :

1. **Maturation rapide de la bibliothèque standard et du compilateur (Go 1.24 → Go 1.26)** :
   - **Go 1.24 (février 2025)** : directive `tool` dans `go.mod`, type `os.Root` pour confiner les accès fichiers contre les traversées de répertoire (`../`), méthodes de test `t.Context()`, `t.Chdir()` et `b.Loop()`, pointeurs faibles `weak.Pointer`, module cryptographique FIPS 140-3 natif (`crypto/fips140`, `GOFIPS140`, `GODEBUG=fips140=only`), cryptographie post-quantique `crypto/mlkem`, analyseur `tests` dans `go vet` et paquet expérimental `testing/synctest`.
   - **Go 1.25 (août 2025)** : stabilisation de **`testing/synctest`** avec l'API `synctest.Test(t, func(t *testing.T) { ... })` (qui remplace l'ancien `synctest.Run` expérimental), ajout de `sync.WaitGroup.Go()` (mécanisme anti-erreur qui supprime l'oubli de `Add`/`Done`), `GOMAXPROCS` automatiquement adapté aux limites CPU des *cgroups* Linux en conteneur, directive `ignore` dans `go.mod`, analyseurs `waitgroup` et `hostport` dans `go vet`, ramasse-miettes expérimental *Green Tea* (`GOEXPERIMENT=greenteagc`).
   - **Go 1.26 (février 2026)** : promotion du ramasse-miettes **Green Tea** par défaut (réduction typique de 10 à 40 % de la surcharge GC, désactivable via `GOEXPERIMENT=nogreenteagc`), refonte complète de **`go fix`** sur le moteur `go/analysis` avec analyseurs de modernisation et directive `//go:fix inline`, générique **`errors.AsType[T](err)`** typé à la compilation, expression **`new(expr)`** pour allouer un pointeur sur un littéral ou une expression, ainsi que `t.ArtifactDir()` et `testing/cryptotest`.

2. **Refonte cassante de `golangci-lint` v2 (mars 2025 → v2.11+ en 2026)** :
   - Le schéma `.golangci.yml` impose désormais `version: "2"` en tête de fichier.
   - Les formateurs (`gofmt`, `gofumpt`, `goimports`, `gci`) quittent `linters` pour une section dédiée `formatters:` pilotée par la commande `golangci-lint fmt`.
   - Toutes les exclusions implicites de la v1 disparaissent : il faut déclarer explicitement `linters.exclusions.presets` (`comments`, `common-false-positives`, `std-error-handling`, `legacy`) et `linters.exclusions.rules`.
   - La sortie SARIF migre vers `output.formats.sarif.path` (objet YAML, et non plus liste) et le drapeau CLI devient `--output.sarif.path=...` (remplaçant `--out-format`).
   - L'analyseur **`modernize`** (issu de `gopls`) est intégré nativement depuis `golangci-lint` v2.6.0.

3. **Montée en puissance de l'analyse de flux (taint) et d'atteignabilité (reachability)** :
   - `govulncheck` et `osv-scanner` v2 analysent le graphe d'appels Go pour ne signaler que les vulnérabilités réellement exécutables par le code applicatif, avec export SARIF v2.1.0 natif.
   - `gosec` intègre un moteur d'analyse de teinte (*taint analysis*) sur SSA et graphe d'appels CHA (`G701` SQLi, `G702` injection de commandes, `G703` traversée de chemin).

4. **Défense spécifique contre les régressions générées par les agents IA** :
   - Les grands modèles de langage (LLM) génèrent fréquemment des fonctions utilitaires orphelines, des directives `//nolint` abusives et d'anciennes configurations `golangci-lint` v1. L'association `deadcode` + `nolintlint` + `modernize` + `gremlins --diff` + `testing/synctest` ferme précisément ces angles morts.

---

## 2. Taxonomie détaillée (8 catégories)

### Catégorie 1 — Build, gestion des dépendances, reproductibilité Nix et formatage

#### Gestion des modules (`go.mod`, `go.sum`, `go.work`) et directive `tool`

Go impose un graphe de dépendances minimal (algorithme MVS, *Minimal Version Selection*) vérifié cryptographiquement par `go.sum` et le journal de transparence `GOSUMDB` (`sum.golang.org`). Pour garantir un build strict et hermétique :

- **Verrouillage de lecture** : exécuter systématiquement les builds et tests CI avec `-mod=readonly` afin d'interdire toute modification silencieuse de `go.mod` ou `go.sum`.
- **Directive `toolchain`** : déclarer explicitement la version minimale (`go 1.25.0`) dans `go.mod`, tout en laissant Nix fournir le binaire du compilateur (`GOTOOLCHAIN=local` dans le `devShell` Nix afin d'empêcher Go de télécharger une autre version sur Internet à l'exécution).
- **Piège de la directive `tool` (Go 1.24+) — pollution transitive** : bien que `go get -tool` remplace l'ancien fichier `tools.go`, ajouter des outils lourds (`golangci-lint`, générateurs Kubernetes ou Protobuf) dans le `go.mod` racine mélange leurs dépendances transitives avec celles de l'application. Cela alourdit `go.sum`, provoque des conflits de versions et génère de fausses alertes SCA.
  - **Règle d'architecture pour `template-golang`** : fournir tous les outils CLI de vérification via **Nix (`nix/parts/golang.nix`)**. Si un gabarit enfant doit épingler un générateur Go absent de Nixpkgs, l'isoler dans un module séparé `tools/go.mod` invoqué via `go tool -modfile=tools/go.mod <outil>` et exclure `./tools` via la directive `ignore ./tools` (Go 1.25+) ou un répertoire isolé.
- **Workspaces (`go.work`)** : utiles en développement local multi-modules, mais incompatibles avec `-mod=vendor` dans les builds Nix. Ne jamais committer `go.work` dans un dépôt mono-module, et forcer `GOWORK=off` dans les dérivations Nix et scripts CI.

#### Builds statiques et reproductibles bit-à-bit

Pour produire des binaires Linux (`amd64` / `arm64`) reproductibles, durcis et compatibles avec des conteneurs `scratch` ou *distroless* :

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

- `CGO_ENABLED=0` élimine toute dépendance dynamique à la `glibc` ou `musl` de l'hôte.
- `-trimpath` supprime les chemins absolus du système de fichiers de l'hôte dans le binaire.
- `-buildmode=pie` produit un exécutable indépendant de sa position en mémoire (compatible ASLR sur `linux/amd64` et `linux/arm64` avec l'éditeur de liens interne Go).
- `-buildvcs=false` évite que l'état Git local (*dirty tree*) ne casse la reproductibilité.
- Ne jamais injecter `$(date)` dans `-ldflags` : utiliser la date du commit Git ou `SOURCE_DATE_EPOCH`.

#### Reproductibilité Nix : `buildGoModule` vs `gomod2nix`

| Critère | `pkgs.buildGoModule` (standard Nixpkgs) | `gomod2nix` (`nix-community/gomod2nix`) |
| :--- | :--- | :--- |
| **Fonctionnement** | Dérivation à sortie fixe (FOD) en deux phases produisant un `vendorHash` global | Génère un fichier `gomod2nix.toml` qui télécharge chaque module individuellement |
| **Intégration Nixpkgs** | Native (`pkgs.buildGoModule`, `pkgs.buildGo125Module`, etc.) | Entrée de flake externe requise |
| **Granularité du cache** | Un seul changement dans `go.mod` invalide le `vendorHash` complet | Mise en cache par dépendance individuelle |
| **Friction pour agents IA** | Faible (un seul hash à mettre à jour lors d'un ajout de dépendance) | Moyenne (oblige à lancer `gomod2nix generate` après chaque `go get`) |
| **Verdict `template-golang`** | **Choix par défaut** (avec `env.GOWORK = "off";` et `env.CGO_ENABLED = 0;`) | **Option avancée** pour grands monorepos Go sous Nix |

#### Formatage : `gofmt`, `gofumpt`, `goimports`, `gci` et `treefmt-nix`

- **`gofmt`** : standard minimal inclus dans la chaîne Go. Insuffisant seul pour un harnais strict.
- **`gofumpt`** (`pkgs.gofumpt`) : sur-ensemble strict de `gofmt` (supprime les lignes vides superflues, normalise les littéraux octaux `0o`, simplifie les expressions, aligne les règles sur la version de Go).
- **`gci`** (`pkgs.gci`) : impose un ordre déterministe et personnalisable des blocs d'imports (`standard`, `default`, `localmodule`), ce que `goimports` gère de manière moins rigide.
- **Orchestration recommandée** : configurer `gofumpt` et `gci` dans la section `formatters:` de `.golangci.yml` (v2) **et** déclarer `programs.gofumpt.enable = true;` dans `treefmt-nix` (`nix/parts/golang.nix`) afin que `nix fmt` et `golangci-lint fmt` restent strictement cohérents.

---

### Catégorie 2 — Compilateur, `go vet`, et méta-linters sémantiques

#### Le compilateur Go et `go vet`

Le compilateur Go refuse déjà les imports inutilisés, les variables locales inutilisées et les conversions implicites de types. L'outil officiel `go vet` complète cette passe avec des analyseurs basés sur `go/analysis` :

- **Analyseurs par défaut clés (2025–2026)** : `copylocks` (copie de `sync.Mutex`), `printf` (chaînes de formatage), `stdversion` (utilisation d'API plus récentes que la directive `go` de `go.mod`), `tests` (Go 1.24 : signatures invalides de tests/benchmarks/fuzzers), `waitgroup` (Go 1.25 : `wg.Add` appelé dans une goroutine), `hostport` (Go 1.25 : concaténation `host:port` cassant IPv6 au lieu de `net.JoinHostPort`), `nilfunc`, `loopclosure`, `unreachable`.
- **Analyseurs complémentaires (`golang.org/x/tools`)** : `shadow` (masquage de variables, notamment `err` redéclaré dans un bloc interne) et `nilness` (déréférencements `nil` intraproceduraux évidents). Activer `shadow` et `nilness` via le réglage `linters.settings.govet` dans `golangci-lint` v2 plutôt que dans un appel manuel séparé.

#### `golangci-lint` v2 : architecture et jeu de linters strict

`golangci-lint` v2 est le pivot du contrôle statique en Go. Pour un gabarit Copier héritable, il faut privilégier `linters.default: none` suivi d'une liste explicite de linters activés : cela empêche une mise à jour mineure de `golangci-lint` d'activer par surprise un linter bruyant dans tous les dépôts dérivés.

**Jeu de linters recommandé pour `template-golang`** :

| Groupe | Linters activés | Rôle et justification |
| :--- | :--- | :--- |
| **Correction et erreurs** | `errcheck`, `errorlint`, `wrapcheck`, `nilerr`, `nilnil`, `govet` (avec `shadow`, `nilness`) | Empêche d'ignorer une erreur, impose `errors.Is`/`errors.As`/`%w`, garantit le contexte d'erreur aux frontières de paquets (`wrapcheck`), détecte les retours `return nil` après `if err != nil` (`nilerr`) ou `return nil, nil` ambigus (`nilnil`). |
| **Fuites de ressources et contexte** | `bodyclose`, `sqlclosecheck`, `rowserrcheck`, `noctx`, `contextcheck` | Ferme les corps HTTP (`resp.Body.Close()`), les curseurs SQL et impose la propagation de `context.Context` dans les appels HTTP/SQL/exec. |
| **Sémantique et qualité profonde** | `staticcheck`, `revive`, `gocritic`, `exhaustive`, `unconvert`, `unparam`, `prealloc`, `modernize` | Détecte les bugs subtils (`staticcheck` SA/S/ST/QF), enforce l'idiomatique Go (`revive`, `gocritic`), vérifie l'exhaustivité des `switch` sur énumérations (`exhaustive`), supprime les paramètres inutilisés (`unparam`) et modernise automatiquement vers Go 1.24–1.26 (`modernize`). |
| **Sécurité SAST intégrée** | `gosec` | Exécute les règles AST et d'analyse de teinte (`G701`–`G703`) sur le code applicatif. |
| **Architecture et hygiène IA** | `depguard`, `forbidigo`, `nolintlint`, `cyclop`, `gocognit` | Interdit les paquets obsolètes ou hors frontières (`depguard`), bloque `fmt.Print*` et `http.DefaultClient` (`forbidigo`), impose linter nommé + justification sur tout `//nolint` (`nolintlint`), borne la complexité cyclomatique et cognitive (`cyclop`, `gocognit`). |
| **Journalisation et tests** | `sloglint`, `testifylint`, `usetesting`, `thelper`, `tparallel` | Normalise `log/slog` (`sloglint`), vérifie les assertions `testify`, impose `t.TempDir()`/`t.Setenv()`/`t.Context()`/`t.Chdir()` (`usetesting`), impose `t.Helper()` dans les fonctions d'aide. |

**Compromis critiques (linters à manier avec précaution)** :
- **`exhaustruct`** : force l'initialisation explicite de *tous* les champs d'une `struct`. Très utile pour des objets métier critiques (DTO, commandes, événements), mais extrêmement bruyant sur les structures de la bibliothèque standard (`http.Server`, `http.Client`, `tls.Config`) et les tests. **Recommandation** : désactivé par défaut ou activé uniquement via une règle ciblée sur `internal/domain/...` avec liste blanche.
- **`ireturn`** : interdit de retourner des interfaces (« *accept interfaces, return structs* »). Génère des faux positifs sur les génériques, les erreurs et les fabriques de paquets externes. **Recommandation** : activer avec `allow: [anon, error, empty, stdlib, generic]` ou laisser en opt-in par projet.
- **`wrapcheck`** : peut freiner les petits utilitaires internes si les paquets du module ne sont pas ignorés ; configurer `ignore-package-globs` pour les paquets internes d'erreurs du dépôt.

**Sortie SARIF en v2** :
- En CLI : `golangci-lint run --output.sarif.path=reports/golangci-lint.sarif`
- En fichier `.golangci.yml` v2 : bloc `output.formats.sarif.path`.

---

### Catégorie 3 — Analyse statique avancée, détection de bugs, architecture et code mort

1. **Uber `nilaway` (`pkgs.nilaway`)** :
   - Analyseur statique interprocédural et inter-paquets (construit sur `go/analysis`) développé et déployé à grande échelle par Uber pour prévenir les *nil pointer dereference panics* à la compilation.
   - Modélise finement la propagation de `nil` à travers les structures, tranches, cartes, canaux et retours de fonctions `(val, err)`.
   - **Intégration recommandée** : `nilaway` n'est pas compilé nativement dans le binaire standard de `golangci-lint` (il exige un build personnalisé via le mécanisme de plugins `go.uber.org/nilaway/cmd/gclplugin`). Dans `template-golang`, exécuter **`nilaway ./...` en binaire autonome via `pkgs.nilaway`** dans le gate `--security` ou `--lint` avancé évite toute maintenance d'un binaire `golangci-lint` compilé sur mesure.

2. **`golang.org/x/tools/cmd/deadcode` (`pkgs.gotools`)** :
   - Outil officiel de l'équipe Go utilisant la *Rapid Type Analysis* (RTA) pour construire le graphe d'appels global depuis les fonctions `main` et signaler chaque fonction jamais atteinte.
   - **Rôle clé dans un harnais IA** : les agents IA laissent régulièrement des fonctions d'aide orphelines après une refactorisation, ce que le compilateur Go tolère sur les fonctions de paquet. `deadcode` élimine ce code mort dès le gate `--lint`.
   - **Nuance selon `project_type`** : pour un projet `cli` ou `service`, lancer `deadcode ./...`. Pour une `library` (absence de `package main`), `deadcode` ne trouve aucun point d'entrée : utiliser `deadcode -test ./...` (qui traite les tests comme racines) ou ignorer cette vérification pour les fonctions exportées de l'API publique.

3. **`staticcheck` autonome (`pkgs.go-tools`)** :
   - Référence historique de l'analyse statique Go (Dominik Honnef). Déjà intégré au cœur de `golangci-lint` v2 ; son binaire autonome (`pkgs.go-tools`) n'est nécessaire que si un projet souhaite exécuter `staticcheck` hors `golangci-lint`.

4. **Frontières architecturales : `depguard` vs `go-arch-lint`** :
   - **`depguard`** (intégré dans `golangci-lint` v2) : valide les règles d'import par chemin de fichier (`files:` + `deny:` / `allow:`). Suffisant pour isoler `internal/domain` des pilotes d'infrastructure (ex. interdire `net/http` ou `database/sql` dans le domaine) avec **zéro dépendance binaire supplémentaire**.
   - **`go-arch-lint`** (`fe3dback/go-arch-lint`, schéma `.go-arch-lint.yml` v3) : modélise formellement les composants d'une architecture Hexagonale, Clean ou DDD avec graphe visuel et vérification stricte des dépendances. Absent de Nixpkgs : réservé aux gabarits enfants orientés microservices complexes (`template-grpc-golang`, `template-gin-golang`) via une dérivation `buildGoModule` locale.

5. **`fieldalignment`, `gocyclo`/`gocognit` et `gopls`** :
   - **`fieldalignment`** (`golang.org/x/tools/go/analysis/passes/fieldalignment`) : optimise l'alignement mémoire des champs de `struct`. **Ne pas activer en gate bloquant global** : réordonner les champs pour économiser 8 octets détruit la lisibilité logique et les commentaires groupés. Réserver cet outil aux structures chaudes identifiées par profilage `pprof`.
   - **`cyclop` / `gocognit`** : intégrés dans `golangci-lint` v2 (seuils conseillés : complexité cyclomatique ≤ 15, complexité cognitive ≤ 20). Ils remplacent les binaires autonomes `gocyclo`.
   - **`gopls` (`pkgs.gopls`) et `go fix` (Go 1.26)** : `gopls check` et `go fix -diff ./...` exposent les mêmes analyseurs de modernisation que l'IDE, offrant une boucle de correction automatique sans divergence entre éditeur et CI.

---

### Catégorie 4 — Sécurité SAST, durcissement binaire, Policy-as-Code, Secrets et Supply Chain

#### SAST, vulnérabilités et analyse d'atteignabilité

1. **`govulncheck` (`pkgs.govulncheck`) — outil officiel Go** :
   - Interroge la base officielle `vuln.go.dev` et analyse le graphe d'appels pour distinguer les vulnérabilités présentes dans `go.mod` de celles réellement **atteignables** par les symboles appelés.
   - Supporte le mode source (`govulncheck -format=sarif ./...`) et le mode binaire compilé (`govulncheck -mode=binary ./bin/app`). Produit du SARIF v2.1.0 natif.
2. **`gosec` (`pkgs.gosec` et intégré dans `golangci-lint`)** :
   - Combine analyse AST classique (G101–G602 : cryptographie faible, RNG non sécurisé, `tls.Config{InsecureSkipVerify: true}`, permissions fichiers trop larges) et **analyse de teinte SSA/CHA** (`G701` SQLi, `G702` injection de commandes, `G703` traversée de chemin).
   - Export SARIF natif en mode autonome (`gosec -fmt sarif -out reports/gosec.sarif ./...`). L'exécution via `golangci-lint` mutualise le chargement de l'AST et du typage, mais les mises à jour de `gosec` peuvent durcir `G703` et révéler des chemins non protégés par `os.Root`.
3. **`osv-scanner` v2 (`pkgs.osv-scanner`)** :
   - Scanner multi-écosystèmes de Google (`osv-scanner scan source --format sarif --output-file reports/osv.sarif .`).
   - Effectue par défaut une analyse d'appels (*call analysis*) pour Go, tout en couvrant les autres manifests présents dans le dépôt (images conteneurs, lockfiles annexes, actions CI).
4. **`Trivy` (`pkgs.trivy`)** :
   - Complément idéal pour la chaîne logistique :
     - Scan du système de fichiers et des conteneurs (`trivy fs --format sarif --output reports/trivy.sarif .`).
     - Génération de **SBOM CycloneDX** depuis `go.mod`/`go.sum` (`trivy fs --format cyclonedx --output reports/sbom.cdx.json .`).
     - Scan direct des **binaires Go compilés** : Go embarque la liste des modules dans le binaire via `runtime/debug.BuildInfo`, permettant à Trivy d'auditer l'artefact final de production.
5. **`Semgrep` (`pkgs.semgrep`) et `CodeQL`** :
   - **Semgrep** : utile pour écrire rapidement des règles organisationnelles en YAML (ex. imposer un middleware d'authentification spécifique sur les routes d'un gabarit enfant Gin/Echo), avec sortie `--sarif`. L'édition communautaire réalise une analyse de teinte intraprocédurale ; l'analyse interprocédurale exige Semgrep Pro.
   - **CodeQL** : référence pour l'analyse de teinte interprocédurale sur tout le programme (base relationnelle construite à la compilation), mais trop lente pour une boucle locale d'agent IA → **réserver au pipeline CI GitHub/GitLab**.
6. **`betterleaks` (`pkgs.betterleaks`)** :
   - Scanner de secrets moderne, rapide et à faible empreinte (successeur/alternative performante à Gitleaks), disponible directement dans Nixpkgs. Couvre le code source et l'historique Git ; idéalement hérité depuis `template-base` et rappelé dans le gate `--security`.

#### Policy-as-Code (`OPA / Conftest`) et durcissement applicatif/binaire

- **`OPA / Conftest` (`pkgs.conftest`)** : applique des politiques Rego (`policy/*.rego`) sur les fichiers structurés du dépôt :
  - Validation des métadonnées de dépendances via `go list -m -json all | conftest test --parser json -p policy/gomod -` (interdire les directives `replace` pointant vers des chemins locaux en CI, bloquer les licences incompatibles ou versions majeures non approuvées).
  - Validation des `Containerfile`/`Dockerfile` (image finale `scratch` ou `distroless`, utilisateur non-root, absence de shell) et des manifests CI.
- **Durcissement natif Go (2025–2026)** :
  - **`os.Root` (Go 1.24+)** : remplace les vérifications fragiles à base de `filepath.Clean` + `strings.HasPrefix` pour empêcher toute évasion de répertoire (`CWE-22`) et supprimer proprement les alertes `gosec G703`.
  - **Cryptographie FIPS 140-3 (`crypto/fips140`)** : compilation reproductible compatible FIPS via `GOFIPS140=v1.0.0` (ou `latest`) et mode strict `GODEBUG=fips140=only` pour les services réglementés.
  - **Durcissement binaire** : `-buildmode=pie`, `CGO_ENABLED=0`, `-trimpath`, vérification `GOSUMDB=sum.golang.org` active (jamais `GOSUMDB=off` en CI).

---

### Catégorie 5 — Analyse dynamique, Race Detector, Tests unitaires, Mocking et Couverture

#### Exécution rigoureuse des tests et détection de courses de données

La commande canonique du gate `--unit` combine détection dynamique, anti-flakiness et couverture atomique :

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

- **`-race`** : instrumente les accès mémoire via ThreadSanitizer (TSan). **Point d'attention critique sous Nix** : `-race` exige **`CGO_ENABLED=1`** et un compilateur C (`stdenv.cc` / `gcc`) dans le `devShell`, alors que le build de production utilise `CGO_ENABLED=0`. Le harnais doit donc séparer explicitement la variable `CGO_ENABLED` entre test et build.
- **`-shuffle=on`** : randomise l'ordre des tests et affiche une graine reproductible (`-shuffle=<seed>`) pour révéler les couplages sur état global.
- **`-count=1`** : désactive le cache de résultats de `go test` lors des gates de vérification finale.
- **`-covermode=atomic`** : seul mode de couverture sûr sous concurrence avec `-race`.

#### Concurrence déterministe : `testing/synctest` et `goleak`

- **`testing/synctest` (stable depuis Go 1.25)** : exécute un bloc de test concurrent dans une « bulle » isolée dotée d'une horloge virtuelle. Dès que toutes les goroutines de la bulle sont bloquées (`time.Sleep`, `time.After`, canaux, mutex), l'horloge avance instantanément au prochain événement temporel sans attente réelle. `synctest.Wait()` garantit qu'un état concurrent est stabilisé avant l'assertion. Cela élimine définitivement les `time.Sleep(100 * time.Millisecond)` fragiles dans les tests de retries, timeouts, rate-limiters et caches TTL.
- **`go.uber.org/goleak`** : détecte automatiquement toute goroutine encore active à la fin d'un paquet de tests (`goleak.VerifyTestMain(m)`) ou d'un test individuel (`defer goleak.VerifyNone(t)`). Couplé à `t.Context()` (Go 1.24+), il forme une barrière redoutable contre les fuites de goroutines générées par les LLM.

#### Assertions, Mocking, Tests d'intégration et Couverture

- **Bibliothèque standard vs `stretchr/testify`** : Go 1.24–1.26 enrichit fortement `testing` (`t.Context()`, `t.Chdir()`, `t.TempDir()`, `t.Cleanup()`, `t.ArtifactDir()`, `b.Loop()`). Pour une **bibliothèque** (`project_type: library`), privilégier zéro dépendance externe (`testing` pur) afin de ne pas polluer le `go.mod` des consommateurs. Pour un **service** ou une **CLI**, `stretchr/testify` (`require` / `assert`) est admis sous contrôle strict de `testifylint`.
- **Mocking** :
  - **Faux objets écrits à la main (*fakes*)** : recommandés en priorité sur les petites interfaces idiomatiques (1 à 3 méthodes).
  - **`mockery` v3 (`pkgs.go-mockery`)** : piloté par un fichier central `.mockery.yaml` (sans disperser de directives `//go:generate`), très rapide et bien intégré à `testify`.
  - **`go.uber.org/mock` (`pkgs.mockgen`)** : successeur officiel maintenu par Uber de `golang/mock`, orienté attentes strictes (`EXPECT().Method(...).Times(1)`).
- **`testcontainers-go`** : provisionne de vrais services (PostgreSQL, Redis, Kafka, NATS) en conteneurs éphémères. À réserver aux **gabarits enfants** (`template-gin-golang`, `template-grpc-golang`) derrière le tag de build `//go:build integration` et un gate dédié `--integration` pour garder `--unit` rapide et sans démon Docker.
- **Seuils de couverture** : parser la ligne `total:` de `go tool cover -func=coverage.out` dans `scripts/verify.d/` avec un plancher configurable (ex. `MIN_COVERAGE=80` par défaut, surchargeable par projet).

---

### Catégorie 6 — Fuzzing, Property-Based Testing (PBT), Mutation Testing et Chaos

#### Fuzzing guidé par couverture natif (`go test -fuzz`)

Go intègre un fuzzer guidé par couverture directement dans `go test` :
- Les fonctions `FuzzXxx(f *testing.F)` s'écrivent dans les fichiers `*_test.go` standard.
- Les entrées d'amorçage (`f.Add(...)`) et les cas ayant déclenché une panne enregistrés dans `testdata/fuzz/FuzzXxx/` sont **rejoués automatiquement à chaque `go test ./...`** comme tests de régression déterministes.
- Un gate `--fuzz` dédié exécute une campagne bornée en CI ou avant fusion (ex. `go test -fuzz=^Fuzz -fuzztime=30s -fuzzminimizetime=5s ./...`), cible prioritaire sur tout parseur, décodeur, validateur d'entrée et logique de sérialisation.

#### Property-Based Testing (PBT) : `pgregory.net/rapid`

`pgregory.net/rapid` s'impose en 2025–2026 comme la référence PBT pour Go (inspirée de *Hypothesis* en Python) :
- **Générateurs typés génériques** (`rapid.SliceOf`, `rapid.MapOf`, `rapid.IntRange`, `rapid.Custom`) sans réflexion fragile.
- **Réduction automatique intégrée (*shrinking*)** : remonte l'exemple minimal qui viole l'invariant.
- **Tests de machines à états (*stateful / model-based testing*)** via `rapid.StateMachineActions(m)` et `t.Repeat(...)` : compare une implémentation concurrente ou optimisée à un modèle de référence simple sur des séquences aléatoires d'opérations, en vérifiant les invariants après chaque transition.
- **Comparaison** : `testing/quick` (bibliothèque standard) est figé, sans *shrinking* et ne couvre pas les générateurs complexes ; `gopter` date d'avant les génériques Go et affiche une ergonomie datée. `rapid` les surpasse nettement et s'intègre nativement avec `go test` et `go test -fuzz` via `rapid.MakeFuzz`.

#### Mutation Testing (vérification 2025–2026)

La couverture de lignes mesure le code *exécuté*, pas la pertinence des *assertions* (un piège majeur lorsque les agents IA écrivent des tests superficiels sans assertions strictes). Le mutation testing mesure l'efficacité réelle de la suite de tests :

| Outil | Maintenance (2025–2026) | Forces | Limites & statut Nixpkgs | Verdict `template-golang` |
| :--- | :--- | :--- | :--- | :--- |
| **`gremlins`** (`go-gremlins/gremlins`) | **Active** (v0.6.x+) | Flag `--diff <ref>` pour muter uniquement le diff PR/agent, `test-selection: true`, `.gremlins.yaml`, seuils d'efficacité (`threshold.efficacy`), plugins natifs pour agents IA | Toujours en `0.x` (risque de changements mineurs de CLI/config) ; **absent de Nixpkgs** (empaquetage simple via `buildGoModule`) | **Recommandé** en gate `--mutation` (PR / audit qualité) |
| **`ooze`** (`gtramontina/ooze`) | **Active** | Bibliothèque Go pure (`viruses.Virus`) exécutée dans un test Go, extensible par règles métier, zéro binaire externe | Moins outillé pour le filtrage `--diff` Git en CI | **Alternative légère** pour bibliothèques |
| **`gooze`** (`gooze.dev`) | **Active** (émergent) | Cache incrémental, sharding CI, baselines OCI, pensé pour grands monorepos | Jeune écosystème, absent de Nixpkgs | **À surveiller** pour monorepos |
| **`go-mutesting`** (`zimmski` / `avito-tech`) | **Faible / historique** | Pionnier historique (rapports HTML/JSON chez Avito) | Pas de `--diff` natif ni de sélection fine moderne | **Déconseillé** (supplanté par `gremlins`) |

#### Chaos et injection de pannes

Pour les gabarits enfants distribués (`template-grpc-golang`, `template-k8s-golang`), combiner `testcontainers-go` avec **Toxiproxy** (latence, coupures TCP, bandes passantes réduites) dans les tests d'intégration, et **Chaos Mesh** côté Kubernetes.

---

### Catégorie 7 — Vérification formelle, contrats, modèle mémoire et recherche (2022–2026)

1. **Modèle mémoire Go (révisé en 2022) et primitives typées** :
   - Le modèle mémoire Go garantit la cohérence séquentielle pour les programmes sans courses de données (*DRF-SC*) et formalise les garanties des opérations atomiques (`sync/atomic`).
   - Imposer les types génériques et enveloppes sûres (`atomic.Bool`, `atomic.Int64`, `atomic.Pointer[T]`) plutôt que les fonctions bas niveau sur pointeurs bruts.

2. **`Gobra` (ETH Zurich — Programming Methodology Group)** :
   - Vérificateur déductif modulaire pour Go fondé sur la **logique de séparation**, traduisant du Go annoté (préconditions, postconditions, invariants de boucle, permissions mémoire) vers le langage intermédiaire **Viper** résolu par le solveur SMT **Z3**.
   - Prouve mathématiquement l'absence de courses de données, la sûreté mémoire, l'absence de crash et des propriétés fonctionnelles. Prouvé en production sur des composants réseau critiques (routeur SCION).
   - **Positionnement** : trop lourd pour le socle générique `template-golang`, mais outil de référence en opt-in pour noyaux cryptographiques, parseurs de protocoles ou moteurs de routage.

3. **`FizzBee` et TLA+ / PlusCal** :
   - **FizzBee** propose une syntaxe proche de Python/Starlark (beaucoup plus accessible que TLA+) pour modéliser des protocoles distribués, vérifier des invariants de sûreté et de vivacité (*liveness*), générer des diagrammes d'exécution et conduire des **tests basés sur modèle (MBT) directement contre du code Go**.
   - Complète TLA+ pour valider l'architecture des services distribués (workflows, sagas, verrous distribués, files idempotentes) avant ou pendant l'implémentation par les agents IA.

4. **Détection de deadlocks et travaux académiques (2021–2026)** :
   - **`sasha-s/go-deadlock`** : remplacement direct de `sync.Mutex` et `sync.RWMutex` qui surveille l'ordre d'acquisition des verrous à l'exécution et signale les cycles potentiels (*lock-order inversion*) avant un blocage réel. Intégrable via build tag (`//go:build deadlock`) dans un wrapper interne `internal/syncx`.
   - **Travaux académiques majeurs sur la concurrence Go** :
     - **`GCatch`** (ASPLOS) : analyseur statique sur SSA à contraintes dédié aux bugs bloquants de mauvais usage des canaux (*Blocking Misuse-of-Channel*, BMOC), ayant détecté de vrais deadlocks dans Kubernetes, Docker et gRPC.
     - **`GFix`** : moteur de synthèse automatique de correctifs pour les bugs de canaux détectés par `GCatch`.
     - **`GoAT`** : analyse hybride combinant traçage dynamique des primitives Go (canaux, mutex, `WaitGroup`) et perturbation intelligente de l'ordonnanceur pour forcer les entrelacements rares de goroutines.
   - Ces outils académiques restent difficiles à maintenir en CI industrielle, mais inspirent directement les règles de harnais (préférer `errgroup` + `context.Context` + `wg.Go()` + `testing/synctest` + `goleak`).

---

### Catégorie 8 — Harness Engineering pour agents IA & Architecture héritable (`template-golang` → `template-<techno>-golang`)

#### 8.1 Gates stratifiés « silencieux en cas de succès » (*silent-on-success*)

Un agent IA consomme sa fenêtre de contexte à chaque sortie verbale inutile. Le harnais `template-golang` organise la vérification en couches rapides et composables, n'affichant un diagnostic ciblé qu'en cas d'échec (et n'écrivant les artefacts SARIF/JSON que lorsque `VERIFY_SARIF_DIR` est défini en CI) :

| Gate | Cible de latence | Outils exécutés | Usage agent / CI |
| :--- | :--- | :--- | :--- |
| **`--lint`** | < 10 s | `gofumpt`/`gci` check (`golangci-lint fmt --diff`), `go mod tidy` / `go.sum` drift check, `golangci-lint run` (v2), `deadcode` (adapté au `project_type`) | Boucle rapide après chaque édition |
| **`--unit`** | < 30 s | `CGO_ENABLED=1 go test -mod=readonly -race -shuffle=on -count=1 -covermode=atomic ./...` (inclut tests `synctest`, `rapid`, `goleak`, corpus de régression `Fuzz*`) + contrôle du seuil de couverture | Validation fonctionnelle et concurrence |
| **`--security`** | < 45 s | `govulncheck`, `osv-scanner` v2, `nilaway`, `betterleaks`, `trivy fs`, `conftest` (politiques Rego), export SARIF optionnel | Audit sécurité avant commit / PR |
| **`--fuzz`** | 30–120 s | `go test -fuzz=^Fuzz -fuzztime=...` sur tous les paquets contenant des cibles `Fuzz*` | Gate périodique / pré-release |
| **`--mutation`** | 30–180 s | `gremlins unleash --diff origin/main` (optionnel si installé) | Audit de qualité des assertions sur PR |
| **`--all`** | Complet | Enchaîne `--lint` → `--unit` → `--security` (et vérifie le build statique `CGO_ENABLED=0`) | Validation finale avant livraison |

#### 8.2 Règles concrètes `.agents/stack-golang.md` et pièges récurrents des LLM en Go

Le fichier `.agents/stack-golang.md` injecté par `template-golang` doit énoncer explicitement les invariants suivants pour neutraliser les 12 erreurs les plus fréquentes des agents IA en Go :

1. **Erreurs ignorées ou non enveloppées** : ne jamais ignorer une `error` retournée (y compris dans `defer f.Close()` sur les fichiers ouverts en écriture) ; toujours envelopper avec `fmt.Errorf("context: %w", err)` et inspecter via `errors.Is` ou `errors.AsType[T]` (Go 1.26) / `errors.As`.
2. **`defer` dans une boucle `for`** : ne jamais placer `defer` à l'intérieur d'une boucle (les ressources s'accumulent jusqu'à la fin de la fonction) ; extraire le corps de boucle dans une fonction dédiée.
3. **Propagation de `context.Context`** : tout appel réseau, I/O ou sous-processus reçoit `ctx context.Context` en premier paramètre ; ne jamais créer `context.Background()` au milieu d'un flux de requête ; dans les tests, utiliser `t.Context()`.
4. **Fuites de goroutines** : toute goroutine lancée possède une condition d'arrêt explicite liée à `ctx.Done()` et est synchronisée (`sync.WaitGroup.Go` en Go 1.25+ ou `golang.org/x/sync/errgroup`) ; valider par `goleak.VerifyTestMain(m)`.
5. **Piège d'aliasing de tranches (*slices*) avec `append`** : un sous-slice partage le tableau sous-jacent ; utiliser la syntaxe à trois indices `s[low:high:high]` ou `slices.Clip(s)` / `slices.Clone(s)` avant d'exposer ou de faire un `append`.
6. **Courses de données sur les `map`** : les cartes Go ne sont pas sûres en accès concurrent (crash fatal `fatal error: concurrent map writes`) ; protéger par `sync.RWMutex` ou confiner à une goroutine propriétaire et toujours tester avec `-race`.
7. **Absence de timeouts HTTP** : **interdire** `http.DefaultClient`, `http.Get(...)` et `http.ListenAndServe(...)` (enforcé par `forbidigo` + `gosec`) ; toujours instancier `&http.Client{Timeout: ...}` et `&http.Server{ReadHeaderTimeout: ..., ReadTimeout: ..., WriteTimeout: ..., IdleTimeout: ...}`.
8. **Abus de `//nolint`** : un `//nolint` sans nom de linter ni justification technique est refusé par `nolintlint` (`require-specific: true`, `require-explanation: true`) ; interdiction d'ajouter un `//nolint` pour contourner un test ou un bogue de sécurité.
9. **Hallucination de configuration `golangci-lint` v1** : les LLM génèrent souvent des clés v1 obsolètes (`linters-settings:`, `issues.exclude-rules:`, `--out-format`). Le fichier `.golangci.yml` utilise **exclusivement le schéma `version: "2"`** (`linters.settings:`, `linters.exclusions.rules:`, `formatters:`, `--output.sarif.path`).
10. **Traversée de répertoire sur fichiers** : utiliser `os.OpenRoot(dir)` / `os.Root` (Go 1.24+) pour tout accès fichier dérivé d'une entrée externe, plutôt qu'un bricolage `filepath.Join`.
11. **Pollution de `go.mod` par les outils CLI** : ne jamais exécuter `go get -tool` dans le `go.mod` racine d'un dépôt géré par Nix ; les outils de développement vivent dans `nix/parts/golang.nix` (ou, si indispensable, dans `tools/go.mod` avec `-modfile=tools/go.mod`).
12. **Confusion `CGO_ENABLED` entre test et build** : utiliser `CGO_ENABLED=1` pour `go test -race` et `CGO_ENABLED=0` pour `go build` statique.

#### 8.3 Mécanismes exacts d'héritabilité Copier (`template-base` → `template-golang` → `template-<techno>-golang`)

Pour garantir une composition propre et sans conflit lors des `copier update`, `template-golang` applique quatre mécanismes d'extension déterministes :

1. **Module Nix composable (`nix/parts/golang.nix`)** :
   - Utilise `flake-parts` pour exporter un sous-module `golang` avec des options surchargeables par les gabarits enfants (`golang.goPackage`, `golang.extraDevPackages`, `golang.extraLdflags`, `golang.subPackages`).
   - Enregistre `gofumpt` dans `treefmt-nix` et construit l'artefact via `buildGoModule` lorsque `project_type != "library"`.
   - Un gabarit enfant `template-grpc-golang` ajoute simplement `nix/parts/grpc.nix` avec `pkgs.buf`, `pkgs.protobuf`, `pkgs.protoc-gen-go` sans modifier `nix/parts/golang.nix`.

2. **Chaîne de scripts drop-in (`scripts/verify.d/`)** :
   - `template-base` fournit le routeur `scripts/verify.sh` qui exécute les scripts exécutables dans `scripts/verify.d/` par ordre lexicographique en transmettant les drapeaux (`--lint`, `--unit`, `--security`, `--fuzz`, `--all`).
   - `template-golang` installe `scripts/verify.d/20-golang.sh`.
   - Un gabarit enfant ajoute ses propres scripts numérotés (`scripts/verify.d/25-grpc-buf.sh`, `scripts/verify.d/35-gin-openapi.sh`, `scripts/verify.d/60-integration-testcontainers.sh`) sans jamais éditer `20-golang.sh`.

3. **Politiques Rego extensibles (`policy/`)** :
   - `template-golang` fournit `policy/golang/gomod.rego` et `policy/golang/containerfile.rego` (si `project_type == "service"`).
   - Chaque gabarit enfant ajoute son sous-répertoire (`policy/k8s/`, `policy/grpc/`) automatiquement découvert par `conftest test -p policy/`.

4. **Arborescence standard et paramétrage `project_type: cli | library | service`** :

| Aspect | `project_type: library` | `project_type: cli` | `project_type: service` |
| :--- | :--- | :--- | :--- |
| **Arborescence** | Paquets exportés à la racine (ou sous-paquets publics) + `internal/` | `cmd/<app>/main.go` + `internal/` (zéro `pkg/` par défaut) | `cmd/<service>/main.go` + `internal/{domain,app,adapters,config}/` |
| **Dépendances tests** | Zéro dépendance externe privilégiée (`testing` + `rapid` + `goleak`) | `testing` / `testify` + `rapid` + `goleak` | `testing` / `testify` + `rapid` + `goleak` + `synctest` |
| **Build Nix (`packages.default`)** | Non applicable (vérifié par `checks`) | `buildGoModule` statique (`CGO_ENABLED=0`, `-trimpath`, `-buildmode=pie`) | `buildGoModule` statique + image OCI *distroless/scratch* |
| **Check `deadcode`** | `deadcode -test ./...` (avertissement seulement sur API publique) | `deadcode ./...` (**bloquant**) | `deadcode ./...` (**bloquant**) |
| **`forbidigo`** | Interdit `fmt.Print*` et `log.Print*` | Autorise écriture explicite sur `io.Writer` injecté (`stdout`/`stderr`), interdit `fmt.Print*` global | Interdit `fmt.Print*`, `log.Print*`, `http.DefaultClient`, `http.ListenAndServe` |
| **Extension `.golangci.yml` v2** | Bloc Jinja Copier ou surcharge contrôlée par enfant | Idem | Enfants ajoutent ex. `protogetter` (gRPC), `rowserrcheck`/`sqlclosecheck` (SQL), règles `depguard` par couche |

> **Note sur `pkg/`** : dans l'écosystème Go moderne, éviter de créer un répertoire `pkg/` par défaut pour les services et CLI. Placer tout le code non destiné à être importé par des dépôts tiers dans `internal/` (garanti par le compilateur Go). N'introduire un paquet public (ou `pkg/`) que pour des contrats explicitement partagés.

---

## 3. Matrice comparative synthétique

| Outil | Catégorie | Maturité | Auto-fix | SARIF | Nixpkgs | Coût / Licence | Verdict `template-golang` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`go` (1.24–1.26) & `go vet`** | Build / Compilateur | Très haute | Oui (`go fix` 1.26) | Non | `pkgs.go` | Gratuit / BSD-3 | **Obligatoire** |
| **`gofumpt`** | Formatage | Très haute | Oui | Non | `pkgs.gofumpt` | Gratuit / BSD-3 | **Obligatoire** (`treefmt` + `golangci-lint fmt`) |
| **`gci`** | Formatage imports | Haute | Oui | Non | `pkgs.gci` | Gratuit / MIT | **Obligatoire** (`golangci-lint fmt`) |
| **`treefmt-nix`** | Orchestration format | Très haute | Oui | Non | Flake `numtide/treefmt-nix` | Gratuit / MIT | **Obligatoire** (hérité `template-base`) |
| **`buildGoModule`** | Build Nix | Très haute | Non | Non | Natif Nixpkgs | Gratuit / MIT | **Obligatoire** (`cli` / `service`) |
| **`gomod2nix`** | Build Nix | Moyenne+ | Non | Non | Flake `nix-community/gomod2nix` | Gratuit / MIT | **Optionnel** (monorepos complexes) |
| **`golangci-lint` v2** | Méta-linter | Très haute | Oui (`--fix`, `fmt`) | Oui (`--output.sarif.path`) | `pkgs.golangci-lint` | Gratuit / GPL-3 | **Obligatoire** (gate `--lint`) |
| **`gopls`** | LSP / Modernize | Très haute | Oui (`modernize`) | Non | `pkgs.gopls` | Gratuit / BSD-3 | **Obligatoire** (`devShell`) |
| **`staticcheck`** | Analyse statique | Très haute | Non | Non (via gcl) | `pkgs.go-tools` | Gratuit / MIT | **Obligatoire** (via `golangci-lint` v2) |
| **`nilaway`** | Analyse statique (nil) | Haute | Non | Non (texte/JSON) | `pkgs.nilaway` | Gratuit / Apache-2.0 | **Recommandé** (gate `--security` / `--lint`) |
| **`deadcode`** | Code mort (RTA) | Haute | Non | Non | `pkgs.gotools` | Gratuit / BSD-3 | **Obligatoire** (`cli` / `service`) |
| **`depguard`** | Architecture | Haute | Non | Oui (via gcl) | Inclus `golangci-lint` | Gratuit / MIT | **Obligatoire** (règles d'imports) |
| **`go-arch-lint`** | Architecture DDD/Hex | Moyenne+ | Non | Non | **Absent** (overlay `buildGoModule`) | Gratuit / MIT | **Optionnel** (gabarits enfants complexes) |
| **`fieldalignment`** | Optimisation mémoire | Moyenne+ | Oui (`-fix`) | Non | `pkgs.gotools` (analyseur) | Gratuit / BSD-3 | **Hors gate** (usage ponctuel profilage) |
| **`gosec`** | SAST + Taint (G7xx) | Très haute | Non | Oui (`-fmt sarif`) | `pkgs.gosec` | Gratuit / Apache-2.0 | **Obligatoire** (via `golangci-lint` + SARIF) |
| **`govulncheck`** | SCA atteignabilité | Très haute | Non | Oui (`-format=sarif`) | `pkgs.govulncheck` | Gratuit / BSD-3 | **Obligatoire** (gate `--security`) |
| **`osv-scanner` v2** | SCA multi-écosystème | Haute | Non | Oui (`--format sarif`) | `pkgs.osv-scanner` | Gratuit / Apache-2.0 | **Obligatoire** (gate `--security`) |
| **`Trivy`** | SCA / SBOM / Binaires | Très haute | Non | Oui (`--format sarif`) | `pkgs.trivy` | Gratuit / Apache-2.0 | **Obligatoire** (SBOM CycloneDX + FS/OCI) |
| **`betterleaks`** | Secrets | Haute | Non | Oui / JSON | `pkgs.betterleaks` | Gratuit / MIT | **Obligatoire** (hérité `template-base`) |
| **`OPA / Conftest`** | Policy-as-Code | Très haute | Non | Oui (JSON/TAP) | `pkgs.conftest` | Gratuit / Apache-2.0 | **Obligatoire** (`policy/` extensible) |
| **`Semgrep`** | SAST règles custom | Très haute | Oui (limité) | Oui (`--sarif`) | `pkgs.semgrep` | LGPL-2.1 (CE) / Pro | **Optionnel** (règles métier enfants) |
| **`CodeQL`** | SAST taint interproc. | Très haute | Non | Oui (natif) | Non (CI GitHub) | Gratuit OSS / GHAS | **CI uniquement** (hors boucle agent) |
| **`go test -race` + `synctest`** | Dynamique / Concurrence | Très haute | Non | Non | `pkgs.go` + `stdenv.cc` | Gratuit / BSD-3 | **Obligatoire** (gate `--unit`) |
| **`goleak`** | Fuites goroutines | Très haute | Non | Non | Module Go (`go.mod`) | Gratuit / MIT | **Obligatoire** (tests de paquets) |
| **`mockery` v3** | Mocking | Haute | Générateur | Non | `pkgs.go-mockery` | Gratuit / BSD-3 | **Recommandé** (si mocks générés) |
| **`mockgen` (`uber/mock`)** | Mocking | Très haute | Générateur | Non | `pkgs.mockgen` | Gratuit / Apache-2.0 | **Alternative** à `mockery` |
| **`testcontainers-go`** | Intégration | Très haute | Non | Non | Module Go + Docker/Podman | Gratuit / MIT | **Gabarits enfants** (`//go:build integration`) |
| **`go test -fuzz`** | Fuzzing natif | Très haute | Corpus auto | Non | `pkgs.go` | Gratuit / BSD-3 | **Obligatoire** (parseurs/entrées) |
| **`pgregory.net/rapid`** | PBT + Stateful MBT | Haute | Non | Non | Module Go (`go.mod`) | Gratuit / MPL-2.0 | **Recommandé** (invariants métier) |
| **`gremlins`** | Mutation testing | Moyenne+ (`0.x`) | Non | Non (JSON) | **Absent** (overlay `buildGoModule`) | Gratuit / Apache-2.0 | **Recommandé** (gate `--mutation` sur PR) |
| **`ooze`** | Mutation testing | Moyenne+ | Non | Non | Module Go (`go.mod`) | Gratuit / MIT | **Alternative** légère (`library`) |
| **`sasha-s/go-deadlock`** | Deadlock runtime | Haute | Non | Non | Module Go (`go.mod`) | Gratuit / Apache-2.0 | **Optionnel** (code multi-verrous) |
| **`Gobra` / `FizzBee`** | Vérification formelle | Spécialisée | Non | Non | **Absent** (conteneur/custom) | Gratuit / MPL-2.0 & Apache-2.0 | **Opt-in** (protocoles critiques) |

---

## 4. Angles morts majeurs de l'écosystème Go en 2026

Même avec un harnais complet, huit angles morts structurels subsistent en Go en 2026 et doivent être compensés par la conception logicielle et les règles du harnais :

1. **Absence de sûreté *null* et de types sommes (*sum types*) dans le système de types** : toute interface, pointeur, tranche, carte ou fonction peut valoir `nil` à l'exécution ; les énumérations reposent sur `iota` sans vérification native d'exhaustivité par le compilateur. `nilaway` et `exhaustive` réduisent fortement ce risque mais ne le suppriment pas complètement (notamment à travers la réflexion, les conversions `any` ou l'état partagé concurrent).
2. **Piège des valeurs zéro (*zero-value structs*)** : Go encourage les valeurs zéro utiles, mais une structure métier instanciée partiellement (`User{ID: "1"}`) compile sans erreur en laissant des champs obligatoires à zéro ou `nil`. `exhaustruct` compense ce défaut au prix d'un bruit élevé hors paquets métier.
3. **Aucun détecteur statique officiel de deadlocks et de livelocks** : le compilateur Go ne vérifie pas l'ordre des verrous ni l'équilibrage des canaux. Le détecteur de deadlocks du runtime ne se déclenche que si *toutes* les goroutines du processus sont bloquées simultanément — un deadlock partiel dans un serveur HTTP reste donc totalement silencieux en production sans `goleak`, `go-deadlock` ou `testing/synctest`.
4. **Cécité du Race Detector hors chemins exécutés et coût CGO** : `go test -race` ne trouve une course de données que si deux goroutines accèdent effectivement à la même adresse mémoire pendant le test. Son exigence de `CGO_ENABLED=1` crée en outre un écart d'environnement avec les builds de production `CGO_ENABLED=0` et multiplie la consommation mémoire/CPU par 2 à 10.
5. **Fracture `golangci-lint` v1 vs v2 dans les connaissances des LLM** : la majorité des corpus d'entraînement publics contiennent des configurations v1 (`linters-settings`, `--out-format`, `issues.exclude-rules`). Sans règle explicite dans `.agents/stack-golang.md` et validation de schéma dans `--lint`, les agents IA réintroduisent régulièrement des clés v1 invalides.
6. **Pollution transitive de `go.mod` par la directive `tool` (Go 1.24+)** : l'usage naïf de `go get -tool` dans le module racine gonfle `go.sum`, mélange dépendances de build et de runtime, et fausse les audits SCA. L'isolation via Nix ou `-modfile=tools/go.mod` reste indispensable.
7. **Friction Nix sur `vendorHash` et `go.work`** : `buildGoModule` invalide son `vendorHash` monolithique à la moindre mise à jour de dépendance et échoue lorsque `go.work` est présent sans `GOWORK=off`. De plus, deux outils très utiles (`gremlins`, `go-arch-lint`) restent absents de Nixpkgs et demandent une dérivation `buildGoModule` dédiée dans `nix/parts/golang.nix`.
8. **Limites de l'analyse de teinte SAST face à la réflexion et aux goroutines** : les moteurs d'analyse de teinte (`gosec` G701–G703, Semgrep CE) perdent parfois la trace des données contaminées lorsqu'elles traversent des canaux, des interfaces dynamiques, de la réflexion (`reflect`, `encoding/json`) ou des helpers personnalisés, générant à la fois des faux négatifs et des faux positifs.

---

## 5. Architecture de référence et snippets de configuration concrets

### 5.1 Configuration `.golangci.yml` (schéma v2 vérifié)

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

### 5.2 Script de gate stratifié `scripts/verify.d/20-golang.sh`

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

### 5.3 Module Nix héritable `nix/parts/golang.nix` (`flake-parts` + `treefmt-nix`)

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

### 5.4 Exemple de test combiné : `rapid` PBT (stateless + stateful) + `Fuzz*` + `testing/synctest` + `goleak`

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
