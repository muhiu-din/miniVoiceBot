from uuid import uuid4

from langchain_core.tools import tool

from lesson_01_tools import (
    get_order_status,
    ORDERS
)


# ==========================================
# 1. SIMULATED TICKET DATABASE
# ==========================================

TICKETS = {
    "TKT-1001": {
        "ticket_id": "TKT-1001",
        "order_id": "1002",
        "issue": "Damaged parcel",
        "status": "Under Review"
    }
}


# ==========================================
# 2. RETURN POLICY TOOL
# ==========================================

@tool
def get_return_policy() -> dict:
    """
    Retrieve official company return and refund information.

    Use this tool whenever a customer asks about:

    - Return policy
    - Return eligibility
    - Return deadlines
    - Refund processing time
    - Refund duration
    - How many days a refund takes
    - Required documents for returns
    - Conditions for product returns

    This tool requires no arguments.

    Do not ask the customer for an order ID
    when answering general policy questions.
    """

    return {
        "success": True,
        "return_window_days": 14,
        "condition": "Unused and in original packaging",
        "refund_processing": "5 to 7 business days",
        "proof_of_purchase_required": True
    }

# ==========================================
# 3. CREATE SUPPORT TICKET
# ==========================================

@tool
def create_support_ticket(
    order_id: str,
    issue: str
) -> dict:
    """
    Create a customer support ticket for an existing order.

    Use only when the customer explicitly requests
    complaint registration or ticket creation.

    Requires both the order ID and issue description.
    """

    order_id = order_id.strip()
    issue = issue.strip()

    if order_id not in ORDERS:

        return {
            "success": False,
            "message": "Order not found"
        }

    if not issue:

        return {
            "success": False,
            "message": "Issue description is required"
        }

    if len(issue) > 500:

        return {
            "success": False,
            "message": "Issue description is too long"
        }

    # Prevent an identical duplicate ticket
    # during this experiment.
    for ticket in TICKETS.values():

        if (
            ticket["order_id"] == order_id
            and ticket["issue"].casefold() == issue.casefold()
        ):

            return {
                "success": True,
                "created": False,
                "message": "An identical ticket already exists",
                "ticket_id": ticket["ticket_id"],
                "status": ticket["status"]
            }

    ticket_id = f"TKT-{uuid4().hex[:8].upper()}"

    ticket_data = {
        "ticket_id": ticket_id,
        "order_id": order_id,
        "issue": issue,
        "status": "Open"
    }

    TICKETS[ticket_id] = ticket_data

    return {
        "success": True,
        "created": True,
        "message": "Support ticket created successfully",
        **ticket_data
    }


# ==========================================
# 4. CHECK TICKET STATUS
# ==========================================

@tool
def get_ticket_status(ticket_id: str) -> dict:
    """
    Retrieve the current status of an existing
    customer support ticket using its ticket ID.

    Use this for complaint tracking and ticket updates.
    """

    ticket_id = ticket_id.strip().upper()

    ticket = TICKETS.get(ticket_id)

    if ticket is None:

        return {
            "success": False,
            "message": "Ticket not found"
        }

    return {
        "success": True,
        **ticket
    }


# ==========================================
# 5. TOOL COLLECTION
# ==========================================

CSR_TOOLS = [
    get_order_status,
    get_return_policy,
    create_support_ticket,
    get_ticket_status
]


# ==========================================
# 6. TOOL REGISTRY
# ==========================================

TOOL_REGISTRY = {
    tool.name: tool
    for tool in CSR_TOOLS
}