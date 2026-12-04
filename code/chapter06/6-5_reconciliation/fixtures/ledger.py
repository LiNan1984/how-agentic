def build_ledger(events):
    latest = {}
    for event in events:
        latest[event['order_id']] = event
    return {'orders': list(latest.values()), 'conflicts': []}
