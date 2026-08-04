import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


def parse_package_json(raw: str) -> dict[str, Any] | None:
    """
    Extract dependency package names from package.json text.
    Returns None if JSON is invalid.
    """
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
        return sorted({str(k).strip().lower() for k in section if k})

    return {
        "dependencies": _names(data.get("dependencies")),
        "devDependencies": _names(data.get("devDependencies")),
        "peerDependencies": _names(data.get("peerDependencies")),
        "optionalDependencies": _names(data.get("optionalDependencies")),
    }


def all_package_names(parsed: dict[str, Any]) -> list[str]:
    """Flat unique list across all dependency sections."""
    names: set[str] = set()
    for key in (
        "dependencies",
        "devDependencies",
        "peerDependencies",
        "optionalDependencies",
    ):
        names.update(parsed.get(key) or [])
    return sorted(names)
