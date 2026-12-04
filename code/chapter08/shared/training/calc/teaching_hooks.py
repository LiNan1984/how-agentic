"""Persist actual rollout evidence through the pinned upstream hook interface."""
import hashlib
import json
import os
from pathlib import Path

from agentlightning.hooks import RolloutHooks


class TeachingEvidence(RolloutHooks):
    def on_startup(self, store=None):
        self.folder = Path(os.environ['HOW_AGENTIC_EVIDENCE_DIR']).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)

    def _save(self, rollout, events):
        value = {
            'format_version': 1,
            'rollout': rollout.model_dump(mode='json'),
            'events_by_attempt': events,
            'event_scope': ('last attempt supplied by upstream success hook'
                            if events is not None else 'failure hook does not supply events'),
        }
        name = hashlib.sha256(rollout.rollout_id.encode('utf8')).hexdigest() + '.json'
        path = self.folder / name
        if path.exists():
            if json.loads(path.read_text(encoding='utf8')) != value:
                raise ValueError('Existing rollout evidence differs')
            return
        with path.open('x', encoding='utf8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)

    def on_succeeded(self, rollout, events, store):
        self._save(rollout, {attempt: [event.model_dump(mode='json') for event in rows]
                             for attempt, rows in events.items()})

    def on_failed(self, rollout, store):
        self._save(rollout, None)
