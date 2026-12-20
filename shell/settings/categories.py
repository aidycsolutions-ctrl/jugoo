"""Settings category ordering helpers (UI-toolkit agnostic)."""

from __future__ import annotations

from .manager import SettingsManager
from .schema import CATEGORY_META, EDITOR_ONLY_CATEGORIES, CategoryId

SEARCH_DESTINATION = "__search__"


def ordered_categories(manager: SettingsManager) -> tuple[CategoryId, ...]:
    """Nav order for the settings UI (the order of ``CATEGORY_META``).

    Editor-only pages such as ATAJOS have no SettingDef, so they never appear
    in ``categories_present()``.
    """
    present = set(manager.categories_present()) | set(EDITOR_ONLY_CATEGORIES)
    return tuple(category for category in CATEGORY_META if category in present)
