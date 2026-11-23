"""Shared, immutable stage definitions used by animation and movement."""
from dataclasses import dataclass

@dataclass(frozen=True)
class LifeStage:
    name: str
    abdomen_width: float
    abdomen_height: float
    head_width: float
    head_height: float
    leg_span: float
    leg_sweep: float
    eye_size: float
    eye_spacing: float
    speed: float
    cadence: float
    turn_blend: float
    accent: tuple
    extra_eyes: float

BABY = LifeStage('Baby', 10, 11, 9, 8, 18, 0.80, 3.4, 4.1, 0.84, 1.18, 0.22, (189,157,189), 0)
JUVENILE = LifeStage('Juvenile', 11, 14, 9, 8, 25, 1.00, 3.0, 4.4, 1.08, 1.04, 0.17, (170,151,199), 0.65)
ADULT = LifeStage('Adult', 13, 17, 9.5, 8.5, 30, 1.18, 2.8, 4.8, 0.96, 0.86, 0.12, (151,168,192), 1)

def stage_for_level(level):
    return BABY if level < 5 else JUVENILE if level < 10 else ADULT

@dataclass(frozen=True)
class Specialization:
    key: str
    name: str
    description: str
    planned: str

SPECIALIZATIONS = (
    Specialization('web_architect', 'Web Architect', 'A patient artist of delicate silk.', 'Intricate web patterns and stronger silk.'),
    Specialization('hunter', 'Hunter', 'A curious explorer with a watchful gaze.', 'Tracking and hunting behaviors.'),
    Specialization('night_weaver', 'Night Weaver', 'A gentle guardian of the twilight.', 'Moonlit silk and nighttime routines.'),
)
SPECIALIZATION_BY_KEY = {item.key: item for item in SPECIALIZATIONS}
