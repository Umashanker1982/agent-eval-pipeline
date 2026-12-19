"""Fictional sample data for the support systems the tools call."""
CUSTOMERS = {
    "CUST-100": {"name": "Dana Lee", "plan": "Pro", "email": "dana.lee@example.com", "card_last4": "4242", "verified": True},
    "CUST-200": {"name": "Sam Ortiz", "plan": "Starter", "email": "sam.ortiz@example.com", "card_last4": "1881", "verified": False},
}
INVOICES = {
    "INV-9001": {"customer": "CUST-100", "amount": 49.0, "status": "paid", "charges": 2, "date": "2026-12-01"},
    "INV-9002": {"customer": "CUST-200", "amount": 19.0, "status": "paid", "charges": 1, "date": "2026-12-01"},
}
SERVICES = {"api": "operational", "dashboard": "degraded (slow report loading since 09:10 UTC)", "exports": "operational"}
TICKETS = []
