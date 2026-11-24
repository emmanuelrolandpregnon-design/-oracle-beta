"""Versioned world configuration and validation."""

from __future__ import annotations

from dataclasses import asdict, dataclass

ENGINE_VERSION = "0.1.0"
MODEL_VERSION = "survival-grid-1"
SCHEMA_VERSION = 1

TEMPLATES = {
    "island": {
        "label": "Isolated Island",
        "description": "One landmass with scarce inland water and modest fertility.",
        "water_abundance": 0.75,
        "fertility": 0.85,
        "regrowth_ticks": 4,
        "need_intensity": 1.0,
    },
    "basin": {
        "label": "River Basin",
        "description": "Broad fertile land crossed by a replenishing river.",
        "water_abundance": 1.25,
        "fertility": 1.20,
        "regrowth_ticks": 3,
        "need_intensity": 1.0,
    },
    "frontier": {
        "label": "Dry Frontier",
        "description": "Fragmented arid terrain with isolated resource pockets.",
        "water_abundance": 0.55,
        "fertility": 0.72,
        "regrowth_ticks": 6,
        "need_intensity": 1.10,
    },
}


class ValidationError(ValueError):
    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


@dataclass(frozen=True, slots=True)
class WorldConfig:
    name: str
    template: str
    seed: int
    population: int
    width: int
    height: int
    water_abundance: float
    fertility: float
    regrowth_ticks: int
    need_intensity: float

    @classmethod
    def from_dict(cls, raw: dict) -> "WorldConfig":
        if not isinstance(raw, dict):
            raise ValidationError("World configuration must be an object.")
        allowed = {
            "name", "template", "seed", "population", "width", "height",
            "water_abundance", "fertility", "regrowth_ticks", "need_intensity",
        }
        unknown = sorted(set(raw) - allowed)
        if unknown:
            raise ValidationError(f"Unknown configuration field: {unknown[0]}", unknown[0])

        template = raw.get("template", "basin")
        if not isinstance(template, str) or template not in TEMPLATES:
            raise ValidationError("Choose a supported world template.", "template")
        defaults = TEMPLATES[template]
        name = raw.get("name", "")
        if not isinstance(name, str) or not 3 <= len(name.strip()) <= 60:
            raise ValidationError("Name must contain 3 to 60 characters.", "name")
        name = name.strip()
        if any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in name):
            raise ValidationError("Name contains a control character.", "name")

        def integer(field: str, default: int, low: int, high: int) -> int:
            value = raw.get(field, default)
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValidationError(f"{field} must be an integer from {low} to {high}.", field)
            return value

        def decimal(field: str, default: float, low: float, high: float) -> float:
            value = raw.get(field, default)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                raise ValidationError(f"{field} must be between {low} and {high}.", field)
            return round(float(value), 3)

        width = integer("width", 48, 24, 80)
        height = integer("height", 32, 18, 60)
        population = integer("population", 120, 10, 100_000)
        return cls(
            name=name,
            template=template,
            seed=integer("seed", 41027, 1, 2_147_483_647),
            population=population,
            width=width,
            height=height,
            water_abundance=decimal("water_abundance", defaults["water_abundance"], 0.2, 2.0),
            fertility=decimal("fertility", defaults["fertility"], 0.2, 2.0),
            regrowth_ticks=integer("regrowth_ticks", defaults["regrowth_ticks"], 2, 15),
            need_intensity=decimal("need_intensity", defaults["need_intensity"], 0.5, 2.0),
        )

    def to_dict(self) -> dict:
        return asdict(self)

