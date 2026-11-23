"""Species metadata only: adding a definition does not enable its rendering."""
from dataclasses import dataclass
from evolution import stage_for_level

@dataclass(frozen=True)
class SpeciesDefinition:
    key: str
    display_name: str
    stages: tuple = ((1, 'Young'), (5, 'Growing'), (10, 'Mature'))
    desktop_ready: bool = False

    def life_stage(self, level):
        if self.key == 'spider':
            return stage_for_level(level).name
        return next(name for threshold, name in reversed(self.stages) if level >= threshold)

SPECIES = {
    'spider': SpeciesDefinition('spider', 'Spider', desktop_ready=True),
    'caterpillar': SpeciesDefinition('caterpillar', 'Caterpillar'),
}

def register_species(definition):
    if not isinstance(definition, SpeciesDefinition) or not definition.key or definition.key in SPECIES:
        raise ValueError('Species must have a new, nonempty key')
    thresholds = [item[0] for item in definition.stages]
    if not thresholds or thresholds[0] != 1 or thresholds != sorted(set(thresholds)):
        raise ValueError('Species stages must start at level 1 and increase')
    SPECIES[definition.key] = definition
