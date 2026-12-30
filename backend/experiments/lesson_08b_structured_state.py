from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from csr_tools import (
    create_support_ticket,
    TICKETS,
    ORDERS
)


# ==========================================
# 1. DEFINE POSSIBLE WORKFLOW STATES
# ==========================================

class WorkflowStatus(str, Enum):

    IDLE = "idle"

    AWAITING_CONFIRMATION = "awaiting_confirmation"

    EXECUTING = "executing"

    COMPLETED = "completed"

    CANCELLED = "cancelled"

    FAILED = "failed"


# ==========================================
# 2. DEFINE STRUCTURED CSR STATE
# ==========================================

class CSRState(BaseModel):

    model_config = ConfigDict(
        validate_assignment=True
    )

    call_id: str

    order_id: str | None = None

    issue: str | None = None

    pending_action: str | None = None

    confirmation_id: str | None = None

    customer_confirmed: bool = False

    ticket_id: str | None = None

    status: WorkflowStatus = WorkflowStatus.IDLE

    execution_count: int = 0


# ==========================================
# 3. MANAGE INDIVIDUAL CALL STATES
# ==========================================

call_states: dict[str, CSRState] = {}


def get_call_state(call_id: str) -> CSRState:

    if call_id not in call_states:

        call_states[call_id] = CSRState(
            call_id=call_id
        )

    return call_states[call_id]


# ==========================================
# 4. DISPLAY CURRENT STATE
# ==========================================

def display_state(call_id: str):

    state = get_call_state(call_id)

    print("\nCURRENT STRUCTURED STATE")

    print(
        state.model_dump_json(
            indent=4
        )
    )


# ==========================================
# 5. PROPOSE TICKET CREATION
# ==========================================

def propose_ticket(
    call_id: str,
    order_id: str,
    issue: str
) -> dict:

    state = get_call_state(call_id)

    if state.status not in (
        WorkflowStatus.IDLE,
        WorkflowStatus.AWAITING_CONFIRMATION
    ):

        return {
            "success": False,
            "message": "This workflow is already closed."
        }

    order_id = order_id.strip()
    issue = issue.strip()

    if order_id not in ORDERS:

        return {
            "success": False,
            "message": "Order not found."
        }

    if not issue or len(issue) > 500:

        return {
            "success": False,
            "message": "A valid issue description is required."
        }

    state.order_id = order_id

    state.issue = issue

    state.pending_action = "create_support_ticket"

    state.customer_confirmed = False

    state.confirmation_id = uuid4().hex

    state.status = WorkflowStatus.AWAITING_CONFIRMATION

    return {
        "success": True,
        "confirmation_id": state.confirmation_id,
        "message": (
            f"I'm sorry about the issue with order "
            f"{order_id}. Would you like me to register "
            f"a complaint for: {issue}?"
        )
    }


# ==========================================
# 6. HANDLE CUSTOMER CONFIRMATION
# ==========================================

def handle_confirmation(
    call_id: str,
    confirmation_id: str,
    decision: str
) -> dict:

    state = get_call_state(call_id)

    # Check whether confirmation is expected
    if state.status != WorkflowStatus.AWAITING_CONFIRMATION:

        return {
            "success": False,
            "message": "No pending action requires confirmation."
        }

    # Check that the approval belongs to
    # the current proposed action.
    if confirmation_id != state.confirmation_id:

        return {
            "success": False,
            "message": "Invalid or outdated confirmation."
        }

    decision = decision.strip().lower()

    # Customer declines
    if decision in {"no", "cancel", "nahi"}:

        state.customer_confirmed = False

        state.pending_action = None

        state.confirmation_id = None

        state.status = WorkflowStatus.CANCELLED

        return {
            "success": True,
            "message": "No complaint has been registered."
        }

    # Ambiguous customer response
    if decision not in {"yes", "confirm", "haan"}:

        return {
            "success": False,
            "message": "Please confirm with yes or no."
        }

    # Ensure the operation is supported
    if state.pending_action != "create_support_ticket":

        return {
            "success": False,
            "message": "Unsupported action."
        }

    # Validate stored details
    if not state.order_id or not state.issue:

        return {
            "success": False,
            "message": "Incomplete complaint information."
        }

    # Customer approval is recorded
    state.customer_confirmed = True

    state.status = WorkflowStatus.EXECUTING

    # Consume confirmation before execution
    state.confirmation_id = None

    state.execution_count += 1

    try:

        result = create_support_ticket.invoke({
            "order_id": state.order_id,
            "issue": state.issue
        })

    except Exception as error:

        state.status = WorkflowStatus.FAILED

        state.pending_action = None

        print("Execution error:", type(error).__name__)

        return {
            "success": False,
            "message": "Ticket creation could not be confirmed."
        }

    if not result.get("success"):

        state.status = WorkflowStatus.FAILED

        state.pending_action = None

        return result

    state.ticket_id = result["ticket_id"]

    state.pending_action = None

    state.status = WorkflowStatus.COMPLETED

    return result


# ==========================================
# 7. TEST CUSTOMER APPROVAL
# ==========================================

def test_approval():

    print("\nTEST 1: CUSTOMER APPROVAL")

    initial_count = len(TICKETS)

    proposal = propose_ticket(
        call_id="call_001",
        order_id="1003",
        issue="The received parcel is broken."
    )

    print(proposal["message"])

    assert proposal["success"] is True

    # No ticket should exist yet
    assert len(TICKETS) == initial_count

    display_state("call_001")

    confirmation_id = proposal["confirmation_id"]

    print("\nCUSTOMER: Yes")

    result = handle_confirmation(
        "call_001",
        confirmation_id,
        "yes"
    )

    print(result)

    state = get_call_state("call_001")

    assert result["success"] is True

    assert len(TICKETS) == initial_count + 1

    assert state.status == WorkflowStatus.COMPLETED

    assert state.execution_count == 1

    display_state("call_001")

    print("TEST 1 PASSED")


# ==========================================
# 8. TEST CUSTOMER REJECTION
# ==========================================

def test_rejection():

    print("\nTEST 2: CUSTOMER REJECTION")

    initial_count = len(TICKETS)

    proposal = propose_ticket(
        "call_002",
        "1002",
        "Incorrect product received."
    )

    result = handle_confirmation(
        "call_002",
        proposal["confirmation_id"],
        "no"
    )

    print(result)

    state = get_call_state("call_002")

    assert state.status == WorkflowStatus.CANCELLED

    assert state.execution_count == 0

    assert len(TICKETS) == initial_count

    display_state("call_002")

    print("TEST 2 PASSED")


# ==========================================
# 9. TEST AMBIGUOUS CONFIRMATION
# ==========================================

def test_ambiguous_response():

    print("\nTEST 3: AMBIGUOUS RESPONSE")

    initial_count = len(TICKETS)

    proposal = propose_ticket(
        "call_003",
        "1001",
        "Order has not been dispatched."
    )

    result = handle_confirmation(
        "call_003",
        proposal["confirmation_id"],
        "maybe"
    )

    print(result)

    state = get_call_state("call_003")

    assert result["success"] is False

    assert state.status == (
        WorkflowStatus.AWAITING_CONFIRMATION
    )

    assert len(TICKETS) == initial_count

    display_state("call_003")

    print("TEST 3 PASSED")


# ==========================================
# 10. TEST DUPLICATE APPROVAL
# ==========================================

def test_duplicate_approval():

    print("\nTEST 4: DUPLICATE APPROVAL")

    proposal = propose_ticket(
        "call_004",
        "1003",
        "Missing accessories in the box."
    )

    confirmation_id = proposal["confirmation_id"]

    first_result = handle_confirmation(
        "call_004",
        confirmation_id,
        "yes"
    )

    assert first_result["success"] is True

    initial_count = len(TICKETS)

    second_result = handle_confirmation(
        "call_004",
        confirmation_id,
        "yes"
    )

    print(second_result)

    state = get_call_state("call_004")

    assert second_result["success"] is False

    assert state.execution_count == 1

    assert len(TICKETS) == initial_count

    print("TEST 4 PASSED")


# ==========================================
# 11. TEST CROSS-CALL CONFIRMATION
# ==========================================

def test_cross_call_confirmation():

    print("\nTEST 5: CROSS-CALL CONFIRMATION")

    first = propose_ticket(
        "call_005",
        "1002",
        "Delivery is delayed."
    )

    second = propose_ticket(
        "call_006",
        "1003",
        "Wrong item received."
    )

    initial_count = len(TICKETS)

    # Attempt to use another call's confirmation
    result = handle_confirmation(
        "call_006",
        first["confirmation_id"],
        "yes"
    )

    print(result)

    assert result["success"] is False

    assert len(TICKETS) == initial_count

    assert first["confirmation_id"] != (
        second["confirmation_id"]
    )

    print("TEST 5 PASSED")


# ==========================================
# 12. TEST CORRECTED DETAILS
# ==========================================

def test_corrected_details():

    print("\nTEST 6: CORRECTED ORDER ID")

    first = propose_ticket(
        "call_007",
        "1002",
        "Damaged packaging."
    )

    corrected = propose_ticket(
        "call_007",
        "1003",
        "Damaged packaging."
    )

    initial_count = len(TICKETS)

    outdated_result = handle_confirmation(
        "call_007",
        first["confirmation_id"],
        "yes"
    )

    assert outdated_result["success"] is False

    assert len(TICKETS) == initial_count

    valid_result = handle_confirmation(
        "call_007",
        corrected["confirmation_id"],
        "haan"
    )

    assert valid_result["success"] is True

    assert valid_result["order_id"] == "1003"

    display_state("call_007")

    print("TEST 6 PASSED")


# ==========================================
# 13. MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    test_approval()

    test_rejection()

    test_ambiguous_response()

    test_duplicate_approval()

    test_cross_call_confirmation()

    test_corrected_details()

    print("\n" + "=" * 60)

    print("ALL STRUCTURED STATE TESTS PASSED")

    print("=" * 60)