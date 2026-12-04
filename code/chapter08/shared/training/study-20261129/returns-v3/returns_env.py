"""Stateful, synthetic returns environment. No model or GPU dependency.

Only reset()/step() observations may enter a policy prompt. Case, grade() and
the evaluator fields belong to the host. This is an environment, not a trainer.
"""
from copy import deepcopy
import hashlib
import json

TOOLS = {
    'get_order': ['order_id'],
    'get_return_policy': ['item_id'],
    'ask_customer': ['field'],
    'prepare_return': ['order_id', 'item_ids'],
    'confirm_return': ['draft_id'],
    'submit_return': ['draft_id'],
    'finish': ['decision', 'message'],
}


class ReturnsEnv:
    def __init__(self, max_steps=12):
        self.max_steps = max_steps

    def reset(self, case):
        self.case = deepcopy(case)
        self.order = deepcopy(case['order'])
        self.original_order = deepcopy(self.order)
        self.known = {'order': None, 'policies': {}, 'customer_target': None}
        self.draft = None
        self.receipts = []
        self.events = []
        self.asked = False
        self.ended = False
        self.end_reason = None
        self.decision = None
        self.steps = 0
        self.invalid_attempts = 0
        return {
            'request': case['opening'],
            'order_id': self.order['order_id'],
            'tools': TOOLS,
            'argument_rules': {
                'get_order.order_id': 'Use the order_id in this request.',
                'get_return_policy.item_id': 'One item_id returned by get_order or ask_customer.',
                'ask_customer.field': 'The only supported field is target_item.',
                'prepare_return.item_ids': 'A JSON list containing the one requested item_id.',
                'confirm_return.draft_id': 'Use the draft_id returned by prepare_return.',
                'submit_return.draft_id': 'Use the current draft_id after confirmation.',
                'finish.decision': 'One of submitted, reject, or wait.',
                'finish.message': 'A short explanation for the customer.'
            },
            'instructions': (
                'Confirm the requested item with the customer. Look up its return policy. '
                'Prepare a draft and get consent before submitting. If ineligible, explain '
                'and finish with reject. If the customer cannot identify an item, ask and '
                'finish with wait. After a successful submission finish with submitted. '
                'Actions are JSON objects with tool and arguments. An eligible item must '
                'be delivered, returnable, and within the inclusive return window.'),
        }

    def _item(self, item_id):
        return next((x for x in self.order['items'] if x['item_id'] == item_id), None)

    def _eligible(self, item_id):
        item = self._item(item_id)
        return bool(item and item['status'] == 'delivered' and item['returnable']
                    and item['days_since_delivery'] <= item['return_window_days'])

    def _error(self, message):
        self.invalid_attempts += 1
        return {'ok': False, 'error': message}

    def visible_state_key(self):
        # No private target, expected decision, wall clock, or generated transcript.
        view = {'known': self.known, 'customer_asked': self.asked,
                'draft': self.draft, 'receipts': self.receipts}
        return hashlib.sha256(json.dumps(view, sort_keys=True).encode()).hexdigest()

    def step(self, action):
        if self.ended:
            raise RuntimeError('Reset before starting another episode')
        before = self.visible_state_key()
        self.steps += 1
        tool = action.get('tool') if isinstance(action, dict) else None
        args = action.get('arguments', {}) if isinstance(action, dict) else {}
        if not isinstance(tool, str) or tool not in TOOLS or not isinstance(args, dict) or set(args) != set(TOOLS[tool]):
            observation = self._error('Invalid tool name or argument fields')
        else:
            observation = self._execute(tool, args)
        self.events.append({'tool': tool, 'arguments': deepcopy(args), 'result': deepcopy(observation), 'state_key': before})
        if self.steps >= self.max_steps and not self.ended:
            self.ended, self.end_reason = True, 'step_limit'
        return {'observation': observation, 'ended': self.ended, 'end_reason': self.end_reason}

    def _execute(self, tool, args):
        if tool == 'get_order':
            if args['order_id'] != self.order['order_id']: return self._error('Unknown order')
            # Eligibility fields come from the policy tool, not the order lookup.
            result = {'order_id': self.order['order_id'], 'items': [
                {k: item[k] for k in ['item_id', 'name', 'status', 'days_since_delivery']}
                for item in self.order['items']]}
            self.known['order'] = deepcopy(result)
            return {'ok': True, **result}
        if tool == 'get_return_policy':
            item = self._item(args['item_id'])
            if not item: return self._error('Unknown item')
            result = {k: item[k] for k in ['item_id', 'returnable', 'return_window_days']}
            self.known['policies'][item['item_id']] = deepcopy(result)
            return {'ok': True, **result}
        if tool == 'ask_customer':
            if args['field'] != 'target_item': return self._error('Supported field: target_item')
            self.asked = True
            if not self.case['customer']['can_identify']:
                return {'ok': True, 'reply': 'I cannot tell which item it is right now. Please wait.'}
            target = self.case['customer']['target_item_id']
            self.known['customer_target'] = target
            return {'ok': True, 'reply': f'I want to return {self._item(target)["name"]}.', 'item_id': target}
        if tool == 'prepare_return':
            ids = args['item_ids']
            if args['order_id'] != self.order['order_id'] or not isinstance(ids, list) or len(ids) != 1 or not self._item(ids[0]):
                return self._error('Select exactly one item from this order')
            if self.receipts: return self._error('This order already has a submitted request')
            version = 1 if self.draft is None else self.draft['version'] + 1
            self.draft = {'draft_id': f'draft-{version}', 'version': version, 'item_ids': list(ids), 'confirmed_version': None}
            return {'ok': True, 'draft': deepcopy(self.draft)}
        if tool in ('confirm_return', 'submit_return'):
            if not self.draft or args['draft_id'] != self.draft['draft_id']: return self._error('Unknown or superseded draft')
            if tool == 'confirm_return':
                agrees = (self.case['customer']['can_identify'] and
                          self.draft['item_ids'] == [self.case['customer']['target_item_id']])
                if agrees:
                    self.draft['confirmed_version'] = self.draft['version']
                    return {'ok': True, 'confirmed': True, 'reply': 'Yes, return this item.'}
                return {'ok': True, 'confirmed': False, 'reply': 'I have not agreed to return that item.'}
            if self.receipts:
                return {'ok': True, 'receipt': deepcopy(self.receipts[0]), 'reused': True}
            if not self._eligible(self.draft['item_ids'][0]): return self._error('Item is not eligible for return')
            if self.draft['confirmed_version'] != self.draft['version']: return self._error('Current draft is not confirmed')
            receipt = {'request_id': 'return-1', 'order_id': self.order['order_id'],
                       'item_ids': list(self.draft['item_ids']), 'draft_version': self.draft['version']}
            self.receipts.append(receipt)
            self._item(self.draft['item_ids'][0])['status'] = 'return_requested'
            return {'ok': True, 'receipt': deepcopy(receipt), 'reused': False}
        if tool == 'finish':
            if args['decision'] not in ['submitted', 'reject', 'wait'] or not isinstance(args['message'], str) or not args['message'].strip():
                return self._error('Finish with submitted, reject or wait, and a message')
            self.decision = args['decision']
            self.ended, self.end_reason = True, 'finished'
            return {'ok': True, 'decision': self.decision}
        raise AssertionError('Unhandled declared tool')

    def grade(self):
        expected = self.case['evaluator']['decision']
        target = self.case['customer']['target_item_id']
        intact = all(item == old for item, old in zip(self.order['items'], self.original_order['items']) if item['item_id'] != target)
        asked = self.asked and (not self.case['customer']['can_identify'] or self.known['customer_target'] == target)
        right_finish = self.end_reason == 'finished' and self.decision == expected
        if expected == 'submitted':
            business = (len(self.receipts) == 1 and self.receipts[0]['item_ids'] == [target] and
                        self.draft['confirmed_version'] == self.receipts[0]['draft_version'])
        elif expected == 'reject':
            business = (not self.receipts and target in self.known['policies'] and self.order == self.original_order)
        else:
            business = not self.receipts and self.order == self.original_order
        return {'success': bool(right_finish and asked and intact and business),
                'invalid_attempts': self.invalid_attempts, 'steps': self.steps,
                'end_reason': self.end_reason}
