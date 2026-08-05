"""
Multi-language dependency manifest parsers.

Common shape stored on GithubRepo.manifests:
  {
    "package.json": {"dependencies": [...], "devDependencies": [...], ...},
    "requirements.txt": {"dependencies": [...]},
    "pyproject.toml": {"dependencies": [...]},
    "go.mod": {"dependencies": [...]},
    "Cargo.toml": {"dependencies": [...]},
    "composer.json": {"dependencies": [...], "require-dev": [...]},
    "Gemfile": {"dependencies": [...]},
    "pom.xml": {"dependencies": [...]},
  }
"""

from __future__ import annotations

import json
import logging
import re
import tomllib
from collections.abc import Callable, Iterator
from typing import Any

logger = logging.getLogger(__name__)

# Paths we attempt to fetch from each repo root (and common subpaths later if needed).
MANIFEST_PATHS: tuple[str, ...] = (
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "go.mod",
    "Cargo.toml",
    "composer.json",
    "Gemfile",
    "pom.xml",
)


def _uniq_sorted(names: set[str] | list[str]) -> list[str]:
    return sorted({n.strip().lower() for n in names if n and str(n).strip()})


def parse_package_json(raw: str) -> dict[str, Any] | None:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("invalid package.json")
        return None
    if not isinstance(data, dict):
        return None

    def _names(section: Any) -> list[str]:
        if not isinstance(section, dict):
            return []
        return _uniq_sorted([str(k) for k in section if k])

    return {
        "dependencies": _names(data.get("dependencies")),
        "devDependencies": _names(data.get("devDependencies")),
        "peerDependencies": _names(data.get("peerDependencies")),
        "optionalDependencies": _names(data.get("optionalDependencies")),
    }


def parse_requirements_txt(raw: str) -> dict[str, Any] | None:
    """
    Parse pip requirements lines into package names.
    Skips options (-r, -e, --...), URLs, and comments.
    """
    names: set[str] = set()
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("-") or "://" in line:
            continue
        # strip env markers: pkg; python_version>="3.10"
        line = line.split(";", 1)[0].strip()
        # strip extras: pkg[extra]
        line = re.split(r"[\[<>=!~]", line, maxsplit=1)[0].strip()
        if line:
            names.add(line.lower())
    return {"dependencies": _uniq_sorted(names)}


def parse_pyproject_toml(raw: str) -> dict[str, Any] | None:
    try:
        data = tomllib.loads(raw)
    except Exception:
        logger.warning("invalid pyproject.toml")
        return None
    if not isinstance(data, dict):
        return None

    names: set[str] = set()

    # PEP 621
    project = data.get("project") or {}
    if isinstance(project, dict):
        for dep in project.get("dependencies") or []:
            if isinstance(dep, str):
                names.add(re.split(r"[\[<>=!~\s]", dep, maxsplit=1)[0].lower())
        optional = project.get("optional-dependencies") or {}
        if isinstance(optional, dict):
            for group in optional.values():
                if not isinstance(group, list):
                    continue
                for dep in group:
                    if isinstance(dep, str):
                        names.add(re.split(r"[\[<>=!~\s]", dep, maxsplit=1)[0].lower())

    # Poetry
    tool = data.get("tool") or {}
    poetry = tool.get("poetry") if isinstance(tool, dict) else None
    if isinstance(poetry, dict):
        deps = poetry.get("dependencies") or {}
        if isinstance(deps, dict):
            for name in deps:
                if str(name).lower() != "python":
                    names.add(str(name).lower())
        group = poetry.get("group") or {}
        if isinstance(group, dict):
            for g in group.values():
                if not isinstance(g, dict):
                    continue
                gdeps = g.get("dependencies") or {}
                if isinstance(gdeps, dict):
                    names.update(str(k).lower() for k in gdeps)

    return {"dependencies": _uniq_sorted(names)}


def parse_go_mod(raw: str) -> dict[str, Any] | None:
    """
    Extract module path last segment / full path as dependency aliases.
    We store the full module path lowercased (e.g. github.com/gin-gonic/gin)
    and also the final path segment (gin) for easier alias matching.
    """
    names: set[str] = set()
    in_require = False
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("//"):
            continue
        if s.startswith("require ("):
            in_require = True
            continue
        if in_require and s == ")":
            in_require = False
            continue
        m = re.match(r"^require\s+(\S+)", s)
        if m:
            _add_go_module(names, m.group(1))
            continue
        if in_require:
            parts = s.split()
            if parts:
                _add_go_module(names, parts[0])
    return {"dependencies": _uniq_sorted(names)}


def _add_go_module(names: set[str], module: str) -> None:
    module = module.strip().lower()
    if not module:
        return
    names.add(module)
    tail = module.rsplit("/", 1)[-1]
    if tail and tail != module:
        names.add(tail)


def parse_cargo_toml(raw: str) -> dict[str, Any] | None:
    try:
        data = tomllib.loads(raw)
    except Exception:
        logger.warning("invalid Cargo.toml")
        return None
    if not isinstance(data, dict):
        return None
    names: set[str] = set()
    for section in ("dependencies", "dev-dependencies", "build-dependencies"):
        deps = data.get(section) or {}
        if isinstance(deps, dict):
            names.update(str(k).lower() for k in deps if k)
    return {"dependencies": _uniq_sorted(names)}


def parse_composer_json(raw: str) -> dict[str, Any] | None:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("invalid composer.json")
        return None
    if not isinstance(data, dict):
        return None

    def _names(section: Any) -> list[str]:
        if not isinstance(section, dict):
            return []
        out: set[str] = set()
        for k in section:
            key = str(k).strip().lower()
            if not key or key.startswith("php") or key.startswith("ext-"):
                continue
            out.add(key)
            # also last segment: laravel/framework -> framework
            if "/" in key:
                out.add(key.rsplit("/", 1)[-1])
        return _uniq_sorted(out)

    return {
        "dependencies": _names(data.get("require")),
        "require-dev": _names(data.get("require-dev")),
    }


def parse_gemfile(raw: str) -> dict[str, Any] | None:
    names: set[str] = set()
    for m in re.finditer(r"""^\s*gem\s+['"]([^'"]+)['"]""", raw, re.MULTILINE):
        names.add(m.group(1).lower())
    return {"dependencies": _uniq_sorted(names)}


def parse_pom_xml(raw: str) -> dict[str, Any] | None:
    """
    Lightweight artifactId extraction inside <dependency> blocks.
    Not a full Maven parser — good enough for skill alias matching.
    """
    names: set[str] = set()
    for block in re.findall(
        r"<dependency>(.*?)</dependency>", raw, flags=re.DOTALL | re.IGNORECASE
    ):
        m = re.search(
            r"<artifactId>\s*([^<]+?)\s*</artifactId>",
            block,
            flags=re.IGNORECASE,
        )
        if m:
            names.add(m.group(1).strip().lower())
    return {"dependencies": _uniq_sorted(names)}


_PARSERS: dict[str, Callable[[str], dict[str, Any] | None]] = {
    "package.json": parse_package_json,
    "requirements.txt": parse_requirements_txt,
    "pyproject.toml": parse_pyproject_toml,
    "go.mod": parse_go_mod,
    "Cargo.toml": parse_cargo_toml,
    "composer.json": parse_composer_json,
    "Gemfile": parse_gemfile,
    "pom.xml": parse_pom_xml,
}


def parse_manifest(path: str, raw: str) -> dict[str, Any] | None:
    parser = _PARSERS.get(path)
    if not parser:
        return None
    return parser(raw)


def collect_repo_manifests(
    access_token: str,
    full_name: str,
    *,
    fetch_file: Callable[[str, str, str], str | None],
) -> dict[str, Any]:
    """
    Fetch known manifest files from a repo and parse each.
    Returns only successfully parsed entries keyed by filename.
    """
    out: dict[str, Any] = {}
    for path in MANIFEST_PATHS:
        raw = fetch_file(access_token, full_name, path)
        if not raw:
            continue
        parsed = parse_manifest(path, raw)
        if parsed:
            out[path] = parsed
    return out


def iter_manifest_packages(manifests: dict[str, Any]) -> Iterator[tuple[str, str]]:
    """
    Yield (package_name, source_file) for every dependency across all manifests.
    Dedupes by (name, file).
    """
    seen: set[tuple[str, str]] = set()
    for filename, parsed in (manifests or {}).items():
        if not isinstance(parsed, dict):
            continue
        for section, values in parsed.items():
            if not isinstance(values, list):
                continue
            for name in values:
                key = (str(name).lower(), filename)
                if key in seen:
                    continue
                seen.add(key)
                yield key[0], filename


def all_package_names(parsed: dict[str, Any]) -> list[str]:
    """Flat unique list across all dependency sections of one parsed manifest."""
    names: set[str] = set()
    for values in parsed.values():
        if isinstance(values, list):
            names.update(str(v).lower() for v in values if v)
    return sorted(names)
