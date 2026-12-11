"""Settings category ordering helpers (UI-toolkit agnostic)."""

from __future__ import annotations

from .manager import SettingsManager
from .schema import CategoryId

SEARCH_DESTINATION = "__search__"


def ordered_categories(manager: SettingsManager) -> tuple[CategoryId, ...]:
    """Nav order for the settings UI.

    ``CategoryId.ATAJOS`` (AidyCOS) is catalog-free (no SettingDef), so it never
    appears in ``categories_present()``; insert it once before Avanzado.
    """
    ordered = (CategoryId.GENERAL,) + tuple(
        category
        for category in manager.categories_present()
        if category is not CategoryId.GENERAL
    )
    if CategoryId.ATAJOS in ordered:
        return ordered
    insert_at = len(ordered)
    for index, category in enumerate(ordered):
        if category is CategoryId.AVANZADO:
            insert_at = index
            break
    return ordered[:insert_at] + (CategoryId.ATAJOS,) + ordered[insert_at:]
