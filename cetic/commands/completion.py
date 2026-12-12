"""`cetic completion bash|zsh` : script de complétion STATIQUE.

La complétion de Typer (`--install-completion`) relance `cetic` à chaque Tab :
le binaire autonome met plus d'une seconde à démarrer. Ici, l'arbre des
commandes et de leurs options longues est figé dans le script, que le shell
parcourt seul : réponse immédiate. Contrepartie : à régénérer après une mise à
jour de la CLI, et aucune valeur dynamique (identifiants de ressources).
"""
from __future__ import annotations

from enum import Enum
from typing import Any

import typer

#: Options de Typer remplacées par cette commande : jamais proposées.
_OPTIONS_TYPER = {"--install-completion", "--show-completion"}


class Shell(str, Enum):
    bash = "bash"
    zsh = "zsh"


def arbre_commandes(racine: Any, nom: str = "cetic") -> dict[str, list[str]]:
    """Chemin (« cetic vm create ») → sous-commandes puis options longues.

    Typer embarque sa propre copie de Click : on reconnaît un groupe à ses
    `commands`, une option à son `param_type_name`, sans `isinstance`.
    Les commandes et options cachées ne sont pas proposées."""
    arbre: dict[str, list[str]] = {}

    def visite(cmd: Any, chemin: str) -> None:
        enfants = {n: c for n, c in (getattr(cmd, "commands", None) or {}).items()
                   if not getattr(c, "hidden", False)}
        mots = sorted(enfants)
        for p in cmd.params:
            if getattr(p, "param_type_name", "") != "option" or getattr(p, "hidden", False):
                continue
            mots += [o for o in [*p.opts, *p.secondary_opts]
                     if o.startswith("--") and o not in _OPTIONS_TYPER]
        mots.append("--help")
        arbre[chemin] = list(dict.fromkeys(mots))
        for n, c in enfants.items():
            visite(c, f"{chemin} {n}")

    visite(racine, nom)
    return arbre


_BASH = r'''_cetic_completion() {
    local cur="${COMP_WORDS[COMP_CWORD]}" chemin="cetic" i mot
    for ((i=1; i<COMP_CWORD; i++)); do
        mot="${COMP_WORDS[i]}"
        [[ "$mot" == -* ]] && continue
        [[ -n "${_CETIC_ARBRE["$chemin $mot"]+x}" ]] && chemin="$chemin $mot"
    done
    COMPREPLY=( $(compgen -W "${_CETIC_ARBRE[$chemin]}" -- "$cur") )
}
complete -o default -F _cetic_completion cetic
'''

_ZSH = r'''_cetic() {
    local chemin="cetic" i mot
    for ((i=2; i<CURRENT; i++)); do
        mot="${words[i]}"
        [[ "$mot" == -* ]] && continue
        (( ${+_CETIC_ARBRE[$chemin $mot]} )) && chemin="$chemin $mot"
    done
    compadd -- ${=_CETIC_ARBRE[$chemin]}
}
(( $+functions[compdef] )) || { autoload -Uz compinit && compinit; }
compdef _cetic cetic
'''


def script(shell: Shell, arbre: dict[str, list[str]]) -> str:
    entete = (f"# Complétion {shell.value} de cetic, statique : générée par `cetic completion "
              f"{shell.value}`.\n# Régénérez-la après une mise à jour de la CLI.\n")
    # Noms de commandes et options : lettres, chiffres, tirets. Rien à échapper.
    lignes = "\n".join(f'  ["{k}"]="{" ".join(v)}"' for k, v in arbre.items())
    if shell is Shell.bash:
        # Tableau associatif : bash ≥ 4.2 (macOS livre encore bash 3.2). Plus
        # ancien : le script s'arrête sans erreur, au lieu d'en afficher une à
        # chaque ouverture de shell. Message seulement en shell interactif
        # (pas pour `ssh hôte commande`).
        garde = ('if (( BASH_VERSINFO[0] < 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 2) '
                 ')); then\n  [[ $- == *i* ]] && echo "cetic : complétion bash ignorée, bash ≥ 4.2 '
                 'requis (installé : $BASH_VERSION)." >&2\n  return 0 2>/dev/null || exit 0\nfi\n')
        return f"{entete}{garde}declare -gA _CETIC_ARBRE=(\n{lignes}\n)\n{_BASH}"
    return f"{entete}typeset -gA _CETIC_ARBRE\n_CETIC_ARBRE=(\n{lignes}\n)\n{_ZSH}"


def completion(
    ctx: typer.Context,
    shell: Shell = typer.Argument(..., help="Shell visé : bash ou zsh."),
) -> None:
    """Script de complétion (Tab) instantanée, à charger depuis le profil du shell.

    bash (4.2 ou plus) : cetic completion bash > ~/.cetic-complete.bash, puis
    « source ~/.cetic-complete.bash » dans ~/.bashrc.
    zsh : cetic completion zsh > ~/.cetic-complete.zsh, puis
    « source ~/.cetic-complete.zsh » dans ~/.zshrc.
    """
    racine = ctx.find_root().command
    typer.echo(script(shell, arbre_commandes(racine)), nl=False)
