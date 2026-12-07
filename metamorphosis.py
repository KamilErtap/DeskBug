"""Validated metamorphosis records and deterministic UTC offline development."""
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime
import math
from eggs import as_utc, utc_now

DEFAULT_PUPATION_LEVEL=5
DEFAULT_COCOON_SECONDS=300

class FutureLifecycleError(ValueError):
    pass

@dataclass(frozen=True)
class Cocoon:
    state: str
    started_at: datetime
    duration_seconds: int
    observed_seconds: float=0
    emerged_at: datetime | None=None

    def observe(self,now):
        elapsed=min(self.duration_seconds,max(self.observed_seconds,0,(as_utc(now)-self.started_at).total_seconds()))
        if self.state in ('ready_to_emerge','butterfly'):elapsed=self.duration_seconds
        state=self.state if self.state=='butterfly' else 'ready_to_emerge' if elapsed>=self.duration_seconds else 'cocoon'
        return replace(self,state=state,observed_seconds=elapsed)

    def to_record(self):
        return {'schema_version':1,'state':self.state,'started_at':self.started_at.isoformat(),
                'duration_seconds':self.duration_seconds,'observed_seconds':self.observed_seconds,
                'emerged_at':self.emerged_at.isoformat() if self.emerged_at else None}

    @classmethod
    def from_record(cls,data):
        if isinstance(data,dict) and type(data.get('schema_version')) is int and data['schema_version']>1:
            raise FutureLifecycleError('Lifecycle requires a newer DeskBug version')
        if not isinstance(data,dict) or type(data.get('schema_version')) is not int or data['schema_version']!=1:
            raise ValueError('Unsupported metamorphosis schema')
        try:
            state=data['state'];started=as_utc(data['started_at']);duration=data['duration_seconds'];observed=data.get('observed_seconds',0)
            if state not in ('cocoon','ready_to_emerge','butterfly'):raise ValueError('Invalid lifecycle state')
            if type(duration) is not int or not 1<=duration<=2592000:raise ValueError('Invalid cocoon duration')
            if isinstance(observed,bool) or not isinstance(observed,(float,int)) or not math.isfinite(observed) or not 0<=observed<=duration:
                raise ValueError('Invalid cocoon progress')
            emerged=as_utc(data['emerged_at']) if data.get('emerged_at') is not None else None
            if (state=='butterfly')!=(emerged is not None) or (emerged is not None and emerged<started):raise ValueError('Invalid emergence history')
            if state in ('ready_to_emerge','butterfly') and observed!=duration:raise ValueError('Incomplete development in a completed state')
            return cls(state,started,duration,observed,emerged)
        except (KeyError,TypeError,OverflowError,AttributeError) as error:raise ValueError('Invalid metamorphosis record') from error


def validate_metamorphosis(species,evolution):
    if 'metamorphosis' not in evolution:return
    if species!='caterpillar':raise ValueError('This lineage cannot undergo metamorphosis')
    Cocoon.from_record(evolution['metamorphosis'])

class Metamorphosis:
    def __init__(self,manager,clock=utc_now,minimum_level=5,duration_seconds=300):
        if type(minimum_level) is not int or not 1<=minimum_level<=1000000:raise ValueError('Invalid pupation level')
        if type(duration_seconds) is not int or not 1<=duration_seconds<=2592000:raise ValueError('Invalid cocoon duration')
        self.manager=manager;self.clock=clock;self.minimum_level=minimum_level;self.duration_seconds=duration_seconds

    def view(self,pet_id,now=None):
        pet=self.manager.get(pet_id)
        if pet is None:raise KeyError(pet_id)
        if pet.species!='caterpillar':return 'unavailable',None
        data=pet.evolution_state.get('metamorphosis')
        if data is None:return ('ready_to_pupate' if pet.level>=self.minimum_level else 'caterpillar'),None
        cocoon=Cocoon.from_record(data).observe(self.clock() if now is None else now)
        return cocoon.state,cocoon

    def _save(self,pet,cocoon):
        evolution=deepcopy(pet.evolution_state)
        # Preserve unknown record metadata while updating only lifecycle fields.
        evolution['metamorphosis']={**evolution.get('metamorphosis',{}),**cocoon.to_record()}
        return self.manager.update(pet.id,evolution_state=evolution)

    def start(self,pet_id, *, confirmed=False):
        if confirmed is not True:raise PermissionError('Explicit confirmation required')
        pet=self.manager.get(pet_id)
        state,_=self.view(pet_id)
        if state!='ready_to_pupate':raise ValueError('Pet is not ready to pupate')
        return self._save(pet,Cocoon('cocoon',as_utc(self.clock()),self.duration_seconds))

    def refresh(self,pet_id,now=None):
        state,cocoon=self.view(pet_id,now)
        if cocoon is not None:
            pet=self.manager.get(pet_id)
            original=Cocoon.from_record(pet.evolution_state['metamorphosis'])
            if original!=cocoon:self._save(pet,cocoon)
        return state,cocoon

    def emerge(self,pet_id, *, confirmed=False):
        if confirmed is not True:raise PermissionError('Explicit confirmation required')
        state,cocoon=self.view(pet_id)
        if state!='ready_to_emerge':raise ValueError('Cocoon is not ready to emerge')
        return self._save(self.manager.get(pet_id),replace(cocoon,state='butterfly',emerged_at=max(cocoon.started_at,as_utc(self.clock()))))
