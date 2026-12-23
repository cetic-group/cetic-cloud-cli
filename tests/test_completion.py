"""`cetic completion` : complétion statique, sans relancer la CLI à chaque Tab.

Vérifié ici : l'arbre suit les commandes réelles (cachées exclues), le script
bash complète sans appeler `cetic`, et chaque mot est sûr à figer dans le
script (aucun caractère à échapper)."""
from __future__ import annotations

import re
import shutil
import subprocess

import pytest
import typer
from typer.testing import CliRunner

from cetic.commands.completion import Shell, arbre_commandes, script
from cetic.main import app

runner = CliRunner()


def _arbre() -> dict[str, list[str]]:
    return arbre_commandes(typer.main.get_command(app))


def test_arbre_suit_les_commandes():
    a = _arbre()
    assert {"vm", "monitor", "completion", "--version", "--help"} <= set(a["cetic"])
    assert "scale-set" not in a["cetic"]  # alias caché
    assert {"--install-completion", "--show-completion"}.isdisjoint(a["cetic"])
    assert {"list", "create"} <= set(a["cetic vm"])
    assert "--plan" in a["cetic vm create"]
    assert "cetic monitor key create" in a


def test_mots_surs_a_figer():
    for chemin, mots in _arbre().items():
        assert re.fullmatch(r"[a-z0-9 -]+", chemin), chemin
        for m in mots:
            assert re.fullmatch(r"-{0,2}[a-z0-9][a-z0-9-]*", m), (chemin, m)


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_commande_rend_le_script(shell):
    r = runner.invoke(app, ["completion", shell])
    assert r.exit_code == 0, r.output
    assert '["cetic vm"]=' in r.output
    assert ("complete -o default -F _cetic_completion cetic" in r.output) == (shell == "bash")
    assert ("compdef _cetic cetic" in r.output) == (shell == "zsh")


@pytest.mark.skipif(not shutil.which("bash"), reason="bash absent")
@pytest.mark.parametrize(("mots", "attendu", "absent"), [
    (["cetic", ""], {"vm", "monitor", "--help"}, set()),
    (["cetic", "v"], {"vm", "vpc", "vpn"}, {"monitor"}),
    (["cetic", "vm", "create", "--pl"], {"--plan"}, {"--name"}),
    # Une valeur d'option n'est pas prise pour une sous-commande.
    (["cetic", "vm", "create", "--name", "monitor", "--pl"], {"--plan"}, set()),
])
def test_bash_complete_sans_lancer_cetic(tmp_path, mots, attendu, absent):
    f = tmp_path / "c.bash"
    f.write_text(script(Shell.bash, _arbre()))
    tableau = " ".join(f"'{m}'" for m in mots)
    sortie = subprocess.run(
        ["bash", "-c", (f'source {f}; COMP_WORDS=({tableau}); COMP_CWORD={len(mots) - 1}; '
                        'cetic() { echo APPEL; }; _cetic_completion; printf "%s\\n" "${COMPREPLY[@]}"')],
        capture_output=True, text=True, check=True).stdout.split()
    assert "APPEL" not in sortie
    assert attendu <= set(sortie), sortie
    assert absent.isdisjoint(sortie), sortie


@pytest.mark.skipif(not shutil.which("bash"), reason="bash absent")
@pytest.mark.parametrize(("version", "charge"), [("3 2", False), ("4 1", False), ("4 2", True), ("5 2", True)])
def test_bash_trop_ancien_ignore_sans_erreur(tmp_path, version, charge):
    """macOS livre bash 3.2, sans tableau associatif : le script s'arrête
    proprement au lieu d'échouer à chaque ouverture de shell."""
    f = tmp_path / "c.bash"
    # BASH_VERSINFO est en lecture seule : on simule la version par un tableau.
    f.write_text(script(Shell.bash, _arbre()).replace("BASH_VERSINFO", "FAUX_VERSINFO"))
    r = subprocess.run(
        ["bash", "-ic", f'FAUX_VERSINFO=({version}); source {f}; echo "rc=$?"; complete -p cetic'],
        capture_output=True, text=True, check=False)
    assert "rc=0" in r.stdout
    assert ("_cetic_completion" in r.stdout) is charge, r
    assert ("bash 4.2 or later required" in r.stderr) is not charge
    # Non interactif (ssh hôte commande) : silencieux.
    muet = subprocess.run(["bash", "-c", f"FAUX_VERSINFO=({version}); source {f}"],
                          capture_output=True, text=True, check=False)
    assert muet.returncode == 0 and "4.2" not in muet.stderr
