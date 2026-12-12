# CETIC Cloud CLI

Official command-line interface for [CETIC Cloud Platform](https://docs.cloud.cetic-group.com).

[![Release](https://img.shields.io/github/v/release/cetic-group/cetic-cloud-cli)](https://github.com/cetic-group/cetic-cloud-cli/releases)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue)](LICENSE)

```bash
cetic auth login --sso github
cetic vm create --name web-01 --region RNN --plan small
cetic k8s kubeconfig <cluster-id> > ~/.kube/config
cetic db pg create --name app-db --region RNN --vpc <VPC> --vnet <VNET> --plan small
```

## Installation

### Pre-built binary (recommended)

Download for your platform from the [Releases](https://github.com/cetic-group/cetic-cloud-cli/releases) page.

```bash
# Linux x86_64
curl -L https://github.com/cetic-group/cetic-cloud-cli/releases/latest/download/cetic-linux-amd64 -o cetic
chmod +x cetic && sudo mv cetic /usr/local/bin/

# Linux ARM64
curl -L https://github.com/cetic-group/cetic-cloud-cli/releases/latest/download/cetic-linux-arm64 -o cetic
chmod +x cetic && sudo mv cetic /usr/local/bin/

# macOS Apple Silicon
curl -L https://github.com/cetic-group/cetic-cloud-cli/releases/latest/download/cetic-darwin-arm64 -o cetic
chmod +x cetic && sudo mv cetic /usr/local/bin/

# Windows x86_64 (PowerShell)
Invoke-WebRequest -Uri https://github.com/cetic-group/cetic-cloud-cli/releases/latest/download/cetic-windows-amd64.exe -OutFile cetic.exe
```

> **macOS Gatekeeper** : `xattr -d com.apple.quarantine cetic` si bloqué.
>
> **macOS Intel** : aucun binaire n'est publié pour `darwin-amd64` — la matrice de
> build couvre `linux-amd64`, `linux-arm64`, `darwin-arm64` et `windows-amd64`.
> Sur un Mac Intel, installer depuis les sources (section suivante).

### From source (Python 3.12+)

```bash
pip install git+https://github.com/cetic-group/cetic-cloud-cli.git
```

## Auto-complétion

Complétion des commandes et options par la touche Tab, instantanée (bash 4.2 ou
plus ; sur macOS, le bash livré est trop ancien : installez-en un récent ou
utilisez zsh) :

```bash
# bash
cetic completion bash > ~/.cetic-complete.bash
echo '[ -f ~/.cetic-complete.bash ] && source ~/.cetic-complete.bash' >> ~/.bashrc
source ~/.bashrc

# zsh
cetic completion zsh > ~/.cetic-complete.zsh
echo '[ -f ~/.cetic-complete.zsh ] && source ~/.cetic-complete.zsh' >> ~/.zshrc
source ~/.zshrc
```

Le script contient la liste des commandes de votre version : relancez
`cetic completion …` après une mise à jour de la CLI. `cetic --install-completion`
fonctionne aussi (et couvre fish et PowerShell), mais relance la CLI à chaque
Tab : comptez plus d'une seconde par complétion.

## Configuration

The CLI reads configuration from environment variables (priority over the config file `~/.ccp/config`) :

| Variable | Description | Default |
|---|---|---|
| `CCP_API_KEY` | API key (Bearer token) | — *(optional, overrides the stored credential)* |
| `CCP_API_URL` | API base URL | `https://api.cloud.cetic-group.com` |
| `CCP_REGION` | Region (stored, not yet applied by commands: pass `--region`) | `RNN` |
| `CCP_OUTPUT` | Output format | `table` *(table / json / yaml)* |
| `CCP_LANG` | Language (no effect: the CLI is in French) | `fr` |

> Upgrading from a previous version? Your old config (`~/.config/cetic/config.toml`) is migrated automatically to `~/.ccp/config` on first run.

Generate an API key in the CETIC Cloud console under **Settings → API Keys**, then `cetic auth login --api-key` to store it, or use `cetic auth login --sso github|google` for browser authentication. Email and password login is not available in the CLI: it requires the console login page's anti-bot check.

> **Trousseau système** : les mots de passe admin des registries de conteneurs (`cetic registry`) sont stockés dans le trousseau système via la lib `keyring` (Keychain macOS, libsecret/GNOME Keyring Linux, Credential Manager Windows). Le CLI propose la sauvegarde à la création — vous pouvez aussi répondre `n` et fournir le mot de passe au login interactif.

## Documentation

- [Tour d'horizon des commandes](docs/commandes.md)
- [IAM et comptes de service](docs/iam.md), dont le jeton de compte de service dans le trousseau
- [Réseau](docs/reseau.md) : Application Gateways, IP de sortie dédiée, DNS privé
- [Messagerie hébergée](docs/messagerie.md)
- [Planificateur marche/arrêt](docs/planificateur.md)
- [Nettoyage planifié des images d'une registry](docs/registry.md)
- [CCP Monitor](docs/monitor.md) : espaces, clés, ressources connectées (VM, containers, bases, VPN, registries, load balancers, Application Gateways, bastions), alertes, adresses surveillées

## Development

```bash
# Setup
git clone https://github.com/cetic-group/cetic-cloud-cli.git
cd cetic-cloud-cli
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run from source
cetic --help

# Tests
pytest

# Lint
ruff check .

# Build standalone binary
pyinstaller --clean --noconfirm cetic.spec
./dist/cetic --help
```

## Releases

Releases are published automatically on tag push (`v*`) via GitHub Actions :
- Builds PyInstaller binaries for Linux (amd64/arm64), macOS (Intel/Apple Silicon), Windows
- Uploads to GitHub Releases with SHA256 checksums

The **tag is the single source of truth** for the version : the workflow writes it
into `cetic/__init__.py` and `pyproject.toml` before building, so `cetic --version`
always equals the tag.

```bash
git tag -a v1.6.0 -m "…" && git push origin v1.6.0
```

## License

[Apache 2.0](LICENSE)

## Links

- [Documentation](https://docs.cloud.cetic-group.com)
- [Console](https://console.cloud.cetic-group.com)
- [Terraform Provider](https://github.com/cetic-group/terraform-provider-ccp)
- [Issues](https://github.com/cetic-group/cetic-cloud-cli/issues)
