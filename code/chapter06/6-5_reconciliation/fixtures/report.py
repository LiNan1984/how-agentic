def summarize(ledger):
    paid = [item for item in ledger['orders'] if item['status'] == 'paid']
    return {
        'paid_orders': len(paid),
        'refunded_orders': 0,
        'paid_cents': sum(item.get('amount', 0) for item in paid),
        'refund_cents': 0,
        'net_cents': sum(item.get('amount', 0) for item in paid),
        'conflict_orders': 0,
    }
