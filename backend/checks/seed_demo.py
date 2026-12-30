"""Provision an isolated store for a single-owner, single-customer local installation."""
from uuid import uuid4
from database import get_db
from company_api import (CompanyCreate, DocumentCreate, add_knowledge, company_knowledge,
                         new_company, process_company_document)

NAME = "Harbor Electronics (Demo)"
POLICIES = {
    "Returns and exchanges": "What is the return policy? You can return or exchange an item within 14 days of delivery. Keep the original packaging, accessories and receipt. Start by opening a support ticket with your order number.",
    "Damaged deliveries": "What if my order arrives damaged? Report damage within 48 hours of delivery. Keep the box and take photos of the item and shipping label. Open a ticket with the order number. Our team reviews the evidence before offering a replacement or refund.",
    "Shipping and delivery fees": "How long does delivery take? Standard delivery takes 3 to 5 business days across Pakistan. Shipping costs 250 rupees. Orders of 5000 rupees or more qualify for free standard shipping.",
    "Refund timing": "How long does a refund take? After inspection and approval we refund the original payment method within 5 to 7 business days. A support ticket alone does not approve a refund.",
    "Warranty coverage": "How long is the warranty? All headphones and speakers carry a 12 month warranty against manufacturing defects. Accidental damage and water damage are excluded. Provide your receipt when filing a claim.",
    "Support hours": "When is customer support available? Our support team works Monday through Saturday from 9 AM to 6 PM Pakistan time. The automated assistant accepts tickets 24 hours a day."
}
RECORDS = [
    ("1001", "Processing", "USB charging cable. Packing is scheduled for the next business day."),
    ("1002", "Dispatched", "Wireless headphones. Your parcel has left our Karachi warehouse."),
    ("1003", "Delivered", "Bluetooth speaker. Delivery was confirmed at reception."),
    ("1004", "Delayed", "Phone stand. The courier will retry delivery on the next business day."),
    ("1005", "Refunded", "Power bank. The refund was sent to the original payment method."),
    ("TKT-2001", "Resolved", "Order 1005. Refund approved after inspection."),
    ("TKT-2002", "In progress", "Order 1004. The courier is arranging another delivery attempt."),
    ("TKT-2003", "Open", "Order 1003. The speaker arrived with a cracked case. Awaiting photos.")
]


def seed():
    with get_db() as db:
        owner, = db.execute("SELECT DISTINCT user_id FROM csr_memberships WHERE role='owner'")
        customer, = db.execute("SELECT DISTINCT user_id FROM support_customers")
        existing = db.execute("SELECT id FROM csr_companies WHERE name=?", (NAME,)).fetchone()
    org = existing[0] if existing else new_company(CompanyCreate(name=NAME), {"user_id":owner[0]})["id"]
    with get_db() as db:
        db.execute("INSERT OR IGNORE INTO support_customers(company,user_id,code) VALUES(?,?,?)",
                   (org,customer[0],"C-"+uuid4().hex[:12].upper()))
        code = db.execute("SELECT code FROM support_customers WHERE company=? AND user_id=?", (org,customer[0])).fetchone()[0]
        db.executemany("""INSERT INTO desk_records(company,ref,status,detail,customer,created)
            VALUES(?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(company,ref) DO NOTHING""",
            [(org,*record,code) for record in RECORDS])
    docs = {doc["title"]:doc for doc in company_knowledge(org)["documents"]}
    for title, content in POLICIES.items():
        doc = docs.get(title) or add_knowledge(DocumentCreate(title=title, raw_text=content), org)
        if doc.get("status") != "Indexed":
            process_company_document(doc["id"], org)
        print("Ready", title)
    print("Demo ready", NAME)


if __name__ == "__main__":
    seed()
