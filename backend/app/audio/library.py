"""Validated, deterministic adapters for Mimic's versioned creative-asset library."""
from __future__ import annotations

import json
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = REPO_ROOT / "assets" / "manifest.json"
APPROVED_COMMERCIAL_LICENSES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "CC-BY-2.0", "MIT", "Apache-2.0", "BSD-3-Clause", "Public-Domain"}


class LibraryError(ValueError):
    """An invalid or unavailable library record."""


@dataclass(frozen=True)
class AudioAsset:
    id: str
    asset_type: str
    tags: tuple[str, ...]
    file_location: str
    license: str
    author: str
    source_url: str
    attribution_required: bool
    sha256: str | None = None

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> "AudioAsset":
        required = ("id", "asset_type", "tags", "file_location", "license", "author", "source_url", "attribution_required")
        missing = [field for field in required if field not in record]
        if missing:
            raise LibraryError(f"Asset record is missing required fields: {', '.join(missing)}")
        if not str(record["id"]).strip() or not str(record["license"]).strip():
            raise LibraryError("Asset id and license must not be empty")
        license_id = str(record["license"]).strip()
        if license_id not in APPROVED_COMMERCIAL_LICENSES or "NC" in license_id.upper():
            raise LibraryError(f"Asset {record['id']} uses an unknown or non-commercial license: {license_id}")
        if not str(record["source_url"]).startswith("https://"):
            raise LibraryError(f"Asset {record['id']} must have an HTTPS source URL")
        if not isinstance(record["tags"], list) or not all(isinstance(tag, str) and tag.strip() for tag in record["tags"]):
            raise LibraryError(f"Asset {record['id']} has invalid tags")
        if not isinstance(record["attribution_required"], bool):
            raise LibraryError(f"Asset {record['id']} attribution_required must be boolean")
        return cls(
            id=str(record["id"]), asset_type=str(record["asset_type"]),
            tags=tuple(sorted({str(tag).lower().strip() for tag in record["tags"]})),
            file_location=str(record["file_location"]), license=str(record["license"]),
            author=str(record["author"]), source_url=str(record["source_url"]),
            attribution_required=record["attribution_required"], sha256=record.get("sha256")
        )


@dataclass(frozen=True)
class ScheduledSound:
    asset_id: str
    timestamp: float
    volume: float = 1.0
    event_id: str = ""


class KenneyAudioAdapter:
    """CC0 audio adapter: init loads the catalog, play(t) emits due scheduled sounds."""

    def __init__(self, manifest_path: str | Path = DEFAULT_MANIFEST, *, attribution_path: str | Path | None = None):
        self.manifest_path = Path(manifest_path)
        self.root = self.manifest_path.parent.parent
        self.attribution_path = Path(attribution_path) if attribution_path else self.root / "attribution.txt"
        self.assets: dict[str, AudioAsset] = {}
        self._events: list[ScheduledSound] = []
        self._next_event = 0
        self.initialized = False

    def init(self) -> "KenneyAudioAdapter":
        try:
            data = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise LibraryError(f"Unable to load audio manifest: {exc}") from exc
        if data.get("schema_version") != "1.0.0" or not isinstance(data.get("assets"), list):
            raise LibraryError("Unsupported or invalid asset manifest")
        # The shared manifest also contains non-audio creative assets (e.g. Lottie).
        # Validate all records, but expose only sound effects through this adapter.
        parsed_all = [AudioAsset.from_record(record) for record in data["assets"]]
        parsed = [item for item in parsed_all if item.asset_type == "sound_effect"]
        if len({item.id for item in parsed_all}) != len(parsed_all):
            raise LibraryError("Asset ids must be unique")
        self.assets = {item.id: item for item in parsed}
        self.initialized = True
        if self.attribution_path:
            generate_attribution_file(data["assets"], self.attribution_path)
        return self

    def search(self, tags: Iterable[str] = (), *, match_all: bool = False) -> list[AudioAsset]:
        self._require_init()
        wanted = {tag.strip().lower() for tag in tags if tag.strip()}
        matches = [asset for asset in self.assets.values() if (wanted.issubset(set(asset.tags)) if match_all else bool(wanted.intersection(asset.tags)))]
        return sorted(matches, key=lambda asset: asset.id)

    def resolve(self, asset_id_or_tag: str) -> AudioAsset | None:
        self._require_init()
        if asset_id_or_tag in self.assets:
            asset = self.assets[asset_id_or_tag]
            return asset if self.asset_path(asset) is not None else None
        candidates = self.search([asset_id_or_tag])
        return next((asset for asset in candidates if self.asset_path(asset) is not None), None)

    def asset_path(self, asset: AudioAsset) -> Path | None:
        candidate = (self.root / asset.file_location).resolve()
        try:
            candidate.relative_to(self.root.resolve())
        except ValueError:
            return None
        if not candidate.is_file():
            return None
        if asset.sha256:
            digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
            if digest != asset.sha256:
                return None
        return candidate

    def schedule(self, events: Iterable[ScheduledSound]) -> None:
        self._require_init()
        normalized = []
        for event in events:
            if event.timestamp < 0 or not 0 <= event.volume <= 2:
                raise ValueError("Sound timestamps must be non-negative and volume must be between 0 and 2")
            normalized.append(event)
        self._events = sorted(normalized, key=lambda event: (event.timestamp, event.event_id, event.asset_id))
        self._next_event = 0

    def play(self, t: float) -> list[tuple[ScheduledSound, Path | None]]:
        """Return sounds whose timestamps are <= t; each scheduled event is returned once."""
        self._require_init()
        due = []
        while self._next_event < len(self._events) and self._events[self._next_event].timestamp <= t + 1e-9:
            event = self._events[self._next_event]
            asset = self.assets.get(event.asset_id)
            path = self.asset_path(asset) if asset else None
            due.append((event, path))
            self._next_event += 1
        return due

    def dispose(self) -> None:
        self.assets.clear()
        self._events.clear()
        self._next_event = 0
        self.initialized = False

    def _require_init(self) -> None:
        if not self.initialized:
            raise LibraryError("Call init() before using the audio library")


def generate_attribution_file(records: Iterable[dict[str, Any]], output_path: str | Path) -> Path | None:
    """Write stable, human-readable attribution only for assets that require it."""
    required = [r for r in records if r.get("attribution_required") is True]
    if not required:
        return None
    lines = ["Mimic third-party asset attributions", ""]
    for record in sorted(required, key=lambda item: str(item.get("id", ""))):
        lines.extend([
            f"- {record.get('id', 'unknown')}: {record.get('author', 'Unknown author')}",
            f"  License: {record.get('license', 'Unknown license')}",
            f"  Source: {record.get('source_url', 'Unknown source')}",
        ])
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
