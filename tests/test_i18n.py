"""Language of the CLI (cetic-cloud-platform#2540).

English is the default language, French is available with ``CCP_LANG=fr``
or ``cetic config set lang fr``. Guards:

* no em dash in any string the CLI can display (AST scan of the literals,
  docstrings excepted: command help is passed with ``help=tr(...)``);
* no French left outside the catalog (accents or frequent French words);
* every ``tr()`` argument is a literal with a French translation, and the
  catalog holds no stale entry;
* the whole help tree, in English and in French, carries no em dash;
* README and docs are in English.
"""
from __future__ import annotations

import ast
import os
import re
import string
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "cetic"
CATALOG_DIR = PKG / "locale" / "fr"
EM_DASH = "—"
SOURCES = sorted(p for p in PKG.rglob("*.py") if CATALOG_DIR not in p.parents)

# Lettres accentuées du français : absentes de l'anglais de la CLI.
_ACCENTS = re.compile(r"[àâçéèêëîïôùûüœÀÂÇÉÈÊËÎÏÔÙÛÜŒ]")
# Mots français fréquents qui n'existent pas en anglais.
_FRENCH_WORDS = re.compile(
    r"\b(le|la|les|des|du|une|est|sont|pour|avec|dans|sur|pas|aucun|aucune|"
    r"ou|et|vous|votre|vos|cette|ces|qui|que|déjà|introuvable|supprimé|créé)\b",
    re.IGNORECASE,
)


def looks_french(text: str) -> bool:
    """Heuristique simple : accent français, ou deux mots français fréquents."""
    if _ACCENTS.search(text):
        return True
    return len(set(m.lower() for m in _FRENCH_WORDS.findall(text))) >= 2


def looks_like_prose(text: str) -> bool:
    """Phrase à traduire (au moins trois mots), pas une liste de valeurs."""
    return "|" not in text and len(re.findall(r"[A-Za-z]{2,}", text)) >= 3 \
        and not text.startswith(("Install completion", "Show completion", "CETIC Cloud"))


# ---------------------------------------------------------------- AST helpers


def _docstring_nodes(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                ids.add(id(body[0].value))
    return ids


def _string_literals(path: Path, *, honor_noqa: bool = True) -> list[tuple[int, str]]:
    """(ligne, texte) de chaque littéral de chaîne, docstrings exclues.

    Les morceaux constants d'une f-string sont inclus. Une ligne qui porte
    ``# i18n: keep`` est exclue (valeur technique, texte de l'API…)."""
    src = path.read_text(encoding="utf-8")
    lines = src.splitlines()
    tree = ast.parse(src)
    docs = _docstring_nodes(tree)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            line = lines[node.lineno - 1] if node.lineno <= len(lines) else ""
            if honor_noqa and "i18n: keep" in line:
                continue
            out.append((node.lineno, node.value))
    return out


def _tr_calls(path: Path) -> list[ast.Call]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr"]


def _rel(p: Path) -> str:
    return str(p.relative_to(ROOT))



# ------------------------------------------------------------------- guards


@pytest.mark.parametrize("path", SOURCES, ids=_rel)
def test_no_em_dash_in_displayed_strings(path: Path) -> None:
    hits = [f"{_rel(path)}:{n}: {s!r}" for n, s in _string_literals(path, honor_noqa=False)
            if EM_DASH in s]
    assert not hits, "em dash in a displayed string:\n" + "\n".join(hits)


@pytest.mark.parametrize("path", SOURCES, ids=_rel)
def test_no_french_outside_catalog(path: Path) -> None:
    hits = [f"{_rel(path)}:{n}: {s!r}" for n, s in _string_literals(path) if looks_french(s)]
    assert not hits, "French text outside cetic/locale/fr:\n" + "\n".join(hits)


@pytest.mark.parametrize("path", SOURCES, ids=_rel)
def test_tr_arguments_are_literals(path: Path) -> None:
    bad = []
    for call in _tr_calls(path):
        ok = (len(call.args) == 1 and not call.keywords
              and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str))
        if not ok:
            bad.append(f"{_rel(path)}:{call.lineno}: {ast.unparse(call)}")
    assert not bad, "tr() takes one string literal (no f-string):\n" + "\n".join(bad)


def _used_messages() -> dict[str, str]:
    used: dict[str, str] = {}
    for path in SOURCES:
        for call in _tr_calls(path):
            if call.args and isinstance(call.args[0], ast.Constant):
                used.setdefault(call.args[0].value, f"{_rel(path)}:{call.lineno}")
    return used


def _fields(text: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(text) if f is not None}


def _catalog_entries() -> list[tuple[str, str, str]]:
    from cetic.locale.fr import MODULES

    return [(m.__name__, k, v) for m in MODULES for k, v in m.MESSAGES.items()]


def test_every_catalog_module_is_merged() -> None:
    from cetic.locale.fr import MODULES

    on_disk = {p.stem for p in CATALOG_DIR.glob("*.py") if p.stem != "__init__"}
    assert on_disk == {m.__name__.rsplit(".", 1)[1] for m in MODULES}


def test_catalog_has_no_duplicate_key() -> None:
    """Une clé répétée dans un même dict littéral écrase la première sans bruit."""
    dupes = []
    for path in sorted(CATALOG_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            seen: set[str] = set()
            for key in node.keys:
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    if key.value in seen:
                        dupes.append(f"{path.name}:{key.lineno}: {key.value!r}")
                    seen.add(key.value)
    assert not dupes, "duplicate catalog keys:\n" + "\n".join(dupes)


def test_french_catalog_is_complete_and_clean() -> None:
    used = _used_messages()
    entries = _catalog_entries()
    catalog: dict[str, str] = {}
    problems = []
    for module, key, value in entries:
        if key in catalog and catalog[key] != value:
            problems.append(f"{module}: {key!r} translated twice differently")
        catalog[key] = value
        if EM_DASH in key or EM_DASH in value:
            problems.append(f"{module}: em dash in {key!r}")
        if looks_french(key):
            problems.append(f"{module}: msgid is not English: {key!r}")
        if _fields(key) != _fields(value):
            problems.append(f"{module}: placeholders differ: {key!r} -> {value!r}")
    missing = [f"{where}: {msg!r}" for msg, where in used.items() if msg not in catalog]
    stale = [k for k in catalog if k not in used]
    assert not problems, "\n".join(problems)
    assert not missing, "no French translation:\n" + "\n".join(missing)
    assert not stale, "catalog entries no longer used:\n" + "\n".join(map(repr, stale))


def test_tr_is_never_shadowed() -> None:
    """`tr` réaffecté localement casserait la traduction (UnboundLocalError)."""
    bad = []
    for path in SOURCES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Name) and node.id == "tr" and isinstance(node.ctx, ast.Store):
                bad.append(f"{_rel(path)}:{node.lineno}")
            if isinstance(node, ast.arg) and node.arg == "tr":
                bad.append(f"{_rel(path)}:{node.lineno}")
    assert not bad, bad


# ------------------------------------------------------------- help tree


_HELP_DUMP = """
import json, sys, typer
sys.path.insert(0, {root!r})
from cetic.main import app

def walk(cmd, path):
    texts = [cmd.help, cmd.short_help, cmd.epilog]
    for p in cmd.params:
        texts.append(getattr(p, "help", None))
    yield path, [t for t in texts if t]
    # typer >= 0.26 embarque son propre click : pas d'isinstance(click.Group).
    for name, sub in (getattr(cmd, "commands", None) or dict()).items():
        yield from walk(sub, path + " " + name)

print(json.dumps(list(walk(typer.main.get_command(app), "cetic"))))
"""


def _clean_env(tmp_path: Path, **extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("CCP_")}
    env["HOME"] = str(tmp_path)
    env["USERPROFILE"] = str(tmp_path)
    env.update(extra)
    return env


def _help_tree(tmp_path: Path, **extra: str) -> list[tuple[str, list[str]]]:
    import json

    out = subprocess.run([sys.executable, "-c", _HELP_DUMP.format(root=str(ROOT))],
                         env=_clean_env(tmp_path, **extra), capture_output=True, text=True,
                         check=True, timeout=120)
    return json.loads(out.stdout)


def _run_cli(tmp_path: Path, *args: str, **extra: str) -> str:
    code = f"import sys; sys.path.insert(0, {str(ROOT)!r}); from cetic.main import app; app()"
    res = subprocess.run([sys.executable, "-c", code, *args], env=_clean_env(tmp_path, **extra),
                         capture_output=True, text=True, timeout=120)
    return res.stdout + res.stderr


def test_help_tree_english_has_no_em_dash_nor_french(tmp_path: Path) -> None:
    bad = []
    for path, texts in _help_tree(tmp_path):
        for text in texts:
            if EM_DASH in text or looks_french(text):
                bad.append(f"{path}: {text[:120]!r}")
    assert not bad, "\n".join(bad)


def test_help_tree_french_has_no_em_dash(tmp_path: Path) -> None:
    tree = _help_tree(tmp_path, CCP_LANG="fr")
    bad = [f"{path}: {t[:120]!r}" for path, texts in tree for t in texts if EM_DASH in t]
    assert not bad, "\n".join(bad)
    # Le français est bien servi : hors valeurs d'énumération et noms propres
    # (« PostgreSQL », « in | out »…), les aides diffèrent de l'anglais.
    english = dict((path, texts) for path, texts in _help_tree(tmp_path))
    pairs = [(a, b) for path, texts in tree for a, b in zip(english[path], texts)]
    same = [a for a, b in pairs if a == b and looks_like_prose(a)]
    assert not same, "help not translated into French:\n" + "\n".join(same)


def test_every_command_has_help(tmp_path: Path) -> None:
    missing = [path for path, texts in _help_tree(tmp_path) if not texts]
    assert not missing, missing


# ------------------------------------------------------------ language choice


def test_default_language_is_english(tmp_path: Path) -> None:
    out = _run_cli(tmp_path, "config", "--help")
    assert "CETIC Cloud CLI configuration" in out
    assert "Configuration CLI CETIC Cloud" not in out


def test_ccp_lang_fr_switches_to_french(tmp_path: Path) -> None:
    out = _run_cli(tmp_path, "config", "--help", CCP_LANG="fr")
    assert "Configuration CLI CETIC Cloud" in out


def test_config_set_lang_fr_switches_to_french(tmp_path: Path) -> None:
    out = _run_cli(tmp_path, "config", "set", "lang", "fr")
    assert "La CLI parle désormais français" in out
    assert "Configuration CLI CETIC Cloud" in _run_cli(tmp_path, "config", "--help")
    # La variable d'environnement prime sur le fichier.
    assert "CETIC Cloud CLI configuration" in _run_cli(tmp_path, "config", "--help", CCP_LANG="en")


def test_runtime_message_follows_language(monkeypatch: pytest.MonkeyPatch, runner) -> None:
    from cetic import i18n
    from cetic.commands.config_cmd import app as config_app

    monkeypatch.setenv("CCP_LANG", "fr")
    i18n.reset()
    try:
        res = runner.invoke(config_app, ["get", "region"])
        assert "Clé 'region' non définie." in res.output
    finally:
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()
    res = runner.invoke(config_app, ["get", "region"])
    assert "Key 'region' is not set." in res.output


def test_broken_catalog_falls_back_to_english(monkeypatch: pytest.MonkeyPatch) -> None:
    """Catalogue français introuvable ou cassé : l'anglais, sans planter."""
    import builtins

    from cetic import i18n

    real_import = builtins.__import__

    def broken(name, *args, **kwargs):
        if name.startswith("cetic.locale"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setenv("CCP_LANG", "fr")
    monkeypatch.setattr(builtins, "__import__", broken)
    i18n.reset()
    i18n._catalog.cache_clear()
    try:
        assert i18n.tr("Key") == "Key"
    finally:
        monkeypatch.setattr(builtins, "__import__", real_import)
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()
        i18n._catalog.cache_clear()
    assert i18n._catalog("fr")["Key"] == "Clé"


@pytest.mark.parametrize("value,expected", [
    ("fr", "fr"), ("FR", "fr"), ("fr_FR.UTF-8", "fr"), ("en", "en"), ("de", "en"), ("", "en"),
])
def test_language_normalization(monkeypatch: pytest.MonkeyPatch, value: str, expected: str) -> None:
    from cetic import i18n

    monkeypatch.setenv("CCP_LANG", value)
    i18n.reset()
    try:
        assert i18n.language() == expected
    finally:
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()


# --------------------------------------------------------------------- docs


def _doc_files() -> list[Path]:
    files = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
    files += sorted(ROOT.glob("CHANGELOG*"))
    return [f for f in files if f.exists()]


# Mots français admis dans une doc anglaise (noms propres, exemples de valeurs).
_DOC_EXCEPTIONS: set[str] = set()


def _prose_lines(path: Path):
    in_code = False
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        prose = re.sub(r"`[^`]*`", "", line)  # code en ligne
        prose = re.sub(r"\]\([^)]*\)", "]", prose)  # cible des liens
        yield n, prose


@pytest.mark.parametrize("path", _doc_files(), ids=_rel)
def test_docs_are_in_english(path: Path) -> None:
    hits = []
    for n, prose in _prose_lines(path):
        for word in _DOC_EXCEPTIONS:
            prose = prose.replace(word, "")
        if looks_french(prose) or EM_DASH in prose:
            hits.append(f"{_rel(path)}:{n}: {prose.strip()[:120]}")
    assert not hits, "French or em dash in the docs:\n" + "\n".join(hits)


@pytest.mark.parametrize("path", _doc_files(), ids=_rel)
def test_docs_code_blocks_have_no_french_comments(path: Path) -> None:
    hits = []
    in_code = False
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if in_code and "#" in line and looks_french(line.split("#", 1)[1]):
            hits.append(f"{_rel(path)}:{n}: {line.strip()[:120]}")
    assert not hits, "\n".join(hits)
