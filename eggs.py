"""Pure UTC egg timing and validated, versioned incubation records."""
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
import math
from uuid import UUID, uuid5, NAMESPACE_URL
from species import SPECIES

EGG_SCHEMA_VERSION = 1
STARTER_EGG_ID = str(uuid5(NAMESPACE_URL, 'deskbug:starter:caterpillar'))
DEFAULT_INCUBATION_SECONDS = 120


def utc_now():
    return datetime.now(timezone.utc)


def as_utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('Egg timestamps must be timezone-aware')
    return value.astimezone(timezone.utc)


def canonical_id(value):
    try:
        if not isinstance(value,str) or str(UUID(value)) != value:
            raise ValueError('Expected a canonical UUID')
    except (TypeError,AttributeError) as error:
        raise ValueError('Expected a canonical UUID') from error
    return value


@dataclass(frozen=True)
class Egg:
    id: str
    species_id: str
    created_at: datetime
    incubation_seconds: int
    status: str = 'incubating'
    rarity: str | None = None
    visual_variant: str | None = None
    linked_pet_id: str | None = None
    observed_seconds: float = 0
    extra: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def hatch_pet_id(self):
        return str(uuid5(UUID(self.id), 'hatched-pet'))

    def elapsed(self, now):
        seconds = max(0, (as_utc(now)-self.created_at).total_seconds())
        if self.status in ('ready','hatched'):
            return float(self.incubation_seconds)
        return min(self.incubation_seconds, max(self.observed_seconds,seconds))

    def progress(self, now):
        return self.elapsed(now)/self.incubation_seconds

    def remaining(self, now):
        return max(0, self.incubation_seconds-self.elapsed(now))

    def observe(self, now):
        elapsed = self.elapsed(now)
        status = self.status if self.status == 'hatched' else 'ready' if elapsed >= self.incubation_seconds else 'incubating'
        return replace(self, status=status, observed_seconds=elapsed)

    def to_record(self):
        data=deepcopy(self.extra)
        for key in ('id','species_id','incubation_seconds','status','rarity','visual_variant','linked_pet_id','observed_seconds'):
            data[key]=getattr(self,key)
        data['created_at']=as_utc(self.created_at).isoformat()
        return data

    @classmethod
    def from_record(cls,data):
        if not isinstance(data,dict):raise ValueError('Egg must be an object')
        try:
            canonical_id(data['id'])
            if not isinstance(data['species_id'],str) or data['species_id'] not in SPECIES:
                raise ValueError('Unknown egg species')
            created=as_utc(data['created_at'])
            duration=data['incubation_seconds']
            if type(duration) is not int or not 1 <= duration <= 604800:
                raise ValueError('Invalid incubation duration')
            if data['status'] not in ('incubating','ready','hatched'):
                raise ValueError('Invalid egg status')
            for key in ('rarity','visual_variant'):
                value=data.get(key)
                if value is not None and (not isinstance(value,str) or not 1 <= len(value) <= 64):
                    raise ValueError('Invalid egg appearance metadata')
            linked=data.get('linked_pet_id')
            if linked is not None:canonical_id(linked)
            if (data['status']=='hatched') != (linked is not None):
                raise ValueError('Inconsistent egg-to-pet link')
            observed=data.get('observed_seconds',0)
            if isinstance(observed,bool) or not isinstance(observed,(float,int)) or not math.isfinite(observed) or not 0 <= observed <= duration:
                raise ValueError('Invalid observed incubation time')
            keys=('id','species_id','incubation_seconds','status','rarity','visual_variant','linked_pet_id','observed_seconds','created_at')
            return cls(id=data['id'],species_id=data['species_id'],created_at=created,incubation_seconds=duration,
                       status=data['status'],rarity=data.get('rarity'),visual_variant=data.get('visual_variant'),
                       linked_pet_id=linked,observed_seconds=observed,
                       extra={key:deepcopy(value) for key,value in data.items() if key not in keys})
        except (KeyError,TypeError,OverflowError,AttributeError) as error:
            raise ValueError('Invalid egg record') from error


def validate_incubation(document, pets):
    if not isinstance(document,dict) or type(document.get('schema_version')) is not int or document['schema_version'] != EGG_SCHEMA_VERSION:
        raise ValueError('Unsupported incubation schema')
    if type(document.get('starter_claimed')) is not bool or not isinstance(document.get('eggs'),list):
        raise ValueError('Invalid incubation collection')
    eggs=tuple(Egg.from_record(record) for record in document['eggs'])
    if len({egg.id for egg in eggs}) != len(eggs):raise ValueError('Duplicate egg IDs')
    starter=[egg for egg in eggs if egg.id==STARTER_EGG_ID]
    if bool(starter) != document['starter_claimed'] or (starter and starter[0].species_id!='caterpillar'):
        raise ValueError('Starter claim and egg do not agree')
    pet_by_id={pet.id:pet for pet in pets}
    for egg in eggs:
        related=[pet for pet in pets if pet.origin==f'egg:{egg.id}']
        if egg.status=='hatched':
            pet=pet_by_id.get(egg.linked_pet_id)
            if pet is None or egg.linked_pet_id!=egg.hatch_pet_id or pet.species!=egg.species_id or len(related)!=1 or related[0].id!=pet.id:
                raise ValueError('Invalid hatched pet relationship')
        elif related or egg.hatch_pet_id in pet_by_id:
            raise ValueError('Pet exists without committed hatch relationship')
    hatched={egg.linked_pet_id for egg in eggs if egg.status=='hatched'}
    if any(pet.origin and pet.origin.startswith('egg:') and pet.id not in hatched for pet in pets):
        raise ValueError('Orphaned hatch pet')
    return eggs
