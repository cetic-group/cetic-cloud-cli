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

> **macOS Gatekeeper**: run `xattr -d com.apple.quarantine cetic` if the binary is blocked.
>
> **macOS Intel**: no binary is published for `darwin-amd64`. The build matrix
> covers `linux-amd64`, `linux-arm64`, `darwin-arm64` and `windows-amd64`.
> On an Intel Mac, install from source (next section).

### From source (Python 3.12+)

```bash
pip install git+https://github.com/cetic-group/cetic-cloud-cli.git
```

## Shell completion

Instant Tab completion of commands and options (bash 4.2 or later; the bash
shipped with macOS is too old: install a recent one or use zsh):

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

The script holds the command list of your version: run `cetic completion …`
again after upgrading the CLI. `cetic --install-completion` also works (and
covers fish and PowerShell), but it starts the CLI on every Tab: expect more
than one second per completion.

## Configuration

The CLI reads configuration from environment variables (priority over the config file `~/.ccp/config`):

| Variable | Description | Default |
|---|---|---|
| `CCP_API_KEY` | API key (Bearer token) | *(optional, overrides the stored credential)* |
| `CCP_API_URL` | API base URL | `https://api.cloud.cetic-group.com` |
| `CCP_REGION` | Region (stored, not yet applied by commands: pass `--region`) | `RNN` |
| `CCP_OUTPUT` | Output format | `table` *(table / json / yaml)* |
| `CCP_LANG` | CLI language: `en` or `fr` (see [Language](#language)) | `en` |

> Upgrading from a previous version? Your old config (`~/.config/cetic/config.toml`) is migrated automatically to `~/.ccp/config` on first run.

Generate an API key in the CETIC Cloud console under **Settings → API Keys**, then `cetic auth login --api-key` to store it, or use `cetic auth login --sso github|google` for browser authentication. Email and password login is not available in the CLI: it requires the console login page's anti-bot check.

> **System keyring**: the admin passwords of container registries (`cetic registry`) are stored in the system keyring through the `keyring` library (macOS Keychain, libsecret/GNOME Keyring on Linux, Windows Credential Manager). The CLI offers to save the password at creation; you can also answer `n` and type the password at the interactive login.

## Language

The CLI speaks English by default. To switch to French:

```bash
# For the current shell or session
export CCP_LANG=fr

# Persistent, stored in ~/.ccp/config
cetic config set lang fr

# Back to English
cetic config set lang en
```

`CCP_LANG` wins over the value stored in the config file. The `--output json`
and `--output yaml` outputs are never translated: the keys are the same and the
values do not depend on the language. Since this version, a missing value is
`-` in every output. Error messages returned by the API are shown as they are.

## Documentation

- [Command overview](docs/commands.md)
- [IAM and service accounts](docs/iam.md), including the service account token in the keyring
- [Networking](docs/networking.md): Application Gateways, dedicated egress IP, private DNS
- [Hosted email](docs/email.md)
- [Start/stop scheduler](docs/scheduler.md)
- [Scheduled cleanup of registry images](docs/registry.md)
- [CCP Monitor](docs/monitor.md): workspaces, keys, connected resources (VMs, containers, databases, VPN, registries, load balancers, Application Gateways, bastions), alerts, monitored addresses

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

Releases are published automatically on tag push (`v*`) via GitHub Actions:
- Builds PyInstaller binaries for Linux (amd64/arm64), macOS (Apple Silicon) and Windows (amd64)
- Uploads to GitHub Releases with SHA256 checksums

The **tag is the single source of truth** for the version: the workflow writes it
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
