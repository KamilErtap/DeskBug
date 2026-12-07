"""UI-independent needs and presentation preferences."""
from dataclasses import dataclass, asdict
from eggs import DEFAULT_INCUBATION_SECONDS
from metamorphosis import DEFAULT_PUPATION_LEVEL, DEFAULT_COCOON_SECONDS
from persistence import data_directory, read_json, write_json

def bounded(value, default, low=0, high=100):
    try:
        return max(low, min(high, int(value)))
    except (ValueError, TypeError, OverflowError):
        return default

@dataclass
class PetState:
    food: int = 85
    energy: int = 75
    happiness: int = 90

    @classmethod
    def load(cls, path=None):
        data = read_json(path or data_directory() / 'pet_data.json')
        return cls(*(bounded(data.get(key), default) for key, default in [('food',85), ('energy',75), ('happiness',90)]))

    def save(self, path=None):
        return write_json(path or data_directory() / 'pet_data.json', asdict(self))

    def decay(self):
        for key in ('food', 'energy', 'happiness'):
            setattr(self, key, max(0, getattr(self, key) - 1))

@dataclass
class Settings:
    animation_speed: int = 100
    web_visible: bool = True
    pet_visible: bool = True
    rendering_mode: str = "desktop"
    starter_incubation_seconds: int = DEFAULT_INCUBATION_SECONDS
    language: str = "en"
    pupation_level: int = DEFAULT_PUPATION_LEVEL
    cocoon_seconds: int = DEFAULT_COCOON_SECONDS

    @classmethod
    def load(cls, path=None):
        data = read_json(path or data_directory() / 'settings.json')
        return cls(bounded(data.get('animation_speed'),100,50,150),
                   data.get('web_visible') if isinstance(data.get('web_visible'), bool) else True,
                   data.get('pet_visible') if isinstance(data.get('pet_visible'), bool) else True,
                   data.get('rendering_mode') if data.get('rendering_mode') in ('desktop', 'overlay') else 'desktop',
                   bounded(data.get('starter_incubation_seconds'),DEFAULT_INCUBATION_SECONDS,1,604800),
                   data.get('language') if data.get('language') in ('en','tr') else 'en',
                   bounded(data.get('pupation_level'),DEFAULT_PUPATION_LEVEL,1,1000000),
                   bounded(data.get('cocoon_seconds'),DEFAULT_COCOON_SECONDS,1,2592000))

    def save(self, path=None):
        return write_json(path or data_directory() / 'settings.json', asdict(self))
