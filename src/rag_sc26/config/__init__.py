"""Package de configuration : valeurs communes (`BaseSettings`) et presets (`v0`..`v4b`)."""

from rag_sc26.config.base import ROOT_DIR, BaseSettings
from rag_sc26.config.versions import (
    VERSIONS,
    V0Settings,
    V1Settings,
    V2Settings,
    V3bSettings,
    V3Settings,
    V4aSettings,
    V4bSettings,
    V5Settings,
    get_settings,
)

# Alias rétrocompatible : `Settings` pointe sur la baseline v0
Settings = V0Settings

__all__ = [
    "ROOT_DIR",
    "BaseSettings",
    "Settings",
    "V0Settings",
    "V1Settings",
    "V2Settings",
    "V3Settings",
    "V3bSettings",
    "V4aSettings",
    "V4bSettings",
    "V5Settings",
    "VERSIONS",
    "get_settings",
]
