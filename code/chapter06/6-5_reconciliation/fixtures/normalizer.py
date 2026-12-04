def normalize_order(row):
    return {
        'order_id': row['order_id'],
        'version': int(row['version']),
        'amount_cents': int(float(row['amount']) * 100),
        'status': row['status'],
    }
