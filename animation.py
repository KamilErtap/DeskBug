"""Time-based, Qt-independent animation blending. No timers or I/O.

The host supplies elapsed seconds and locomotion. One-shot actions blend into
locomotion; sleep and fright take priority, deferring a level celebration.
"""
import math
from evolution import stage_for_level

DURATIONS = {'waking': 1.2, 'eating': 1.8, 'celebrating': 2.2}
STATES = ('idle', 'walking', 'frightened', 'sleeping', 'waking', 'eating', 'celebrating')

class CharacterAnimation:
    def __init__(self, level=1, profile_provider=stage_for_level):
        self.profile_provider = profile_provider
        self.state = 'idle'
        self.base_state = 'idle'
        self.weights = {key: float(key == 'idle') for key in STATES}
        self.phase = 0.0
        self.event = None
        self.remaining = 0.0
        self.pending_celebration = False
        self.profile = self.profile_provider(level)
        self.appearance = dict(vars(self.profile))

    def trigger(self, event):
        if event not in DURATIONS:
            raise ValueError(f'Unknown animation action: {event}')
        if event == 'celebrating':
            self.pending_celebration = True
        elif self.base_state not in ('sleeping', 'frightened') and self.event != 'waking':
            self.event, self.remaining = event, DURATIONS[event]

    def advance(self, seconds, base_state='idle', level=1, pace=1.0):
        if base_state not in ('idle', 'walking', 'frightened', 'sleeping'):
            raise ValueError(f'Unknown locomotion: {base_state}')
        if not math.isfinite(seconds) or seconds < 0 or not math.isfinite(pace) or pace <= 0:
            raise ValueError('Elapsed seconds and pace must be finite and nonnegative/positive')
        previous_base = self.base_state
        self.base_state = base_state
        # Interrupt before advancing the action clock, so a delayed tick cannot
        # lose a celebration on the same tick that fright or sleep starts.
        if base_state in ('sleeping', 'frightened') and self.event == 'celebrating':
            self.pending_celebration = True
        if self.event:
            self.remaining = max(0, self.remaining - seconds * pace)
            if not self.remaining:
                self.event = None
        if base_state in ('sleeping', 'frightened'):
            if self.event == 'celebrating':
                self.pending_celebration = True
            self.event = None
        elif previous_base == 'sleeping':
            self.event, self.remaining = 'waking', DURATIONS['waking']
        elif self.pending_celebration and self.event is None:
            self.pending_celebration = False
            self.event, self.remaining = 'celebrating', DURATIONS['celebrating']
        self.state = self.event or base_state
        blend = -math.expm1(-seconds * 9 * pace)
        for key in self.weights:
            self.weights[key] += (float(key == self.state) - self.weights[key]) * blend
        self.profile = self.profile_provider(level)
        morph = -math.expm1(-seconds * 3)
        for key, target in vars(self.profile).items():
            old = self.appearance[key]
            if isinstance(target, tuple):
                self.appearance[key] = tuple(a+(b-a)*morph for a,b in zip(old,target))
            elif isinstance(target, (int,float)):
                self.appearance[key] += (target-old)*morph
            else:
                self.appearance[key] = target
        self.phase = (self.phase + seconds * pace * self.profile.cadence * math.tau) % (math.tau * 100)
        return self.state

    @property
    def pauses_movement(self):
        return self.event in DURATIONS
