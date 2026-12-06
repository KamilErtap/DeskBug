"""Species definitions, growth profiles and explicit desktop capabilities."""
from dataclasses import dataclass, field, replace
from evolution import stage_for_level, LifeStage

@dataclass(frozen=True)
class PetCapabilities:
    renderer: str = ''
    builds_silk: bool = False
    uses_nest: bool = False
    specialization: bool = False
    exploration_xp: int = 0
    feed_xp: int = 0
    affection_xp: int = 0
    cursor_radius: float = 100
    escape_speed: float = 5
    pause_bonus: float = 0


CATERPILLAR_PROFILE = LifeStage('Young',10,12,8,8,7,.8,2.8,3.3,.44,.65,.10,(127,168,100),0)


@dataclass(frozen=True)
class SpeciesDefinition:
    key: str
    display_name: str
    stages: tuple = ((1, 'Young'), (5, 'Growing'), (10, 'Mature'))
    desktop_ready: bool = False
    capabilities: PetCapabilities = field(default_factory=PetCapabilities)

    def life_stage(self, level):
        if self.key == 'spider':
            return stage_for_level(level).name
        return next(name for threshold, name in reversed(self.stages) if level >= threshold)

    def animation_profile(self,level):
        if self.capabilities.renderer == 'spider':
            return stage_for_level(level)
        growth=1+min(max(level-1,0),9)*.018
        return replace(CATERPILLAR_PROFILE,name=self.life_stage(level),abdomen_width=10*growth,abdomen_height=12*growth)

SPECIES = {
    'spider': SpeciesDefinition('spider', 'Spider', desktop_ready=True, capabilities=PetCapabilities(renderer='spider',builds_silk=True,uses_nest=True,specialization=True)),
    'caterpillar': SpeciesDefinition('caterpillar', 'Caterpillar',desktop_ready=True,capabilities=PetCapabilities(renderer='caterpillar',exploration_xp=2,feed_xp=2,affection_xp=1,cursor_radius=75,escape_speed=3.5,pause_bonus=.20)),
}

def register_species(definition):
    if not isinstance(definition, SpeciesDefinition) or not definition.key or definition.key in SPECIES:
        raise ValueError('Species must have a new, nonempty key')
    thresholds = [item[0] for item in definition.stages]
    if not thresholds or thresholds[0] != 1 or thresholds != sorted(set(thresholds)):
        raise ValueError('Species stages must start at level 1 and increase')
    SPECIES[definition.key] = definition
