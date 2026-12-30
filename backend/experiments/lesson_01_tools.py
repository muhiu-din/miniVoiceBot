import json

from langchain_core.tools import tool


# Simulated customer orders
ORDERS = {
    "1001": {
        "status": "Processing",
        "delivery": "Not dispatched yet"
    },
    "1002": {
        "status": "Dispatched",
        "delivery": "Expected tomorrow"
    },
    "1003": {
        "status": "Delivered",
        "delivery": "Delivered yesterday"
    }
}


@tool
def get_order_status(order_id: str) -> dict:
    """
    Retrieve the current order status and delivery
    information using an order ID.
    """

    order = ORDERS.get(order_id)

    if order is None:
        return {
            "success": False,
            "message": "Order not found"
        }

    return {
        "success": True,
        "order_id": order_id,
        "status": order["status"],
        "delivery": order["delivery"]
    }


if __name__ == "__main__":

    print("\n1. TOOL NAME")
    print(get_order_status.name)

    print("\n2. TOOL DESCRIPTION")
    print(get_order_status.description)

    print("\n3. TOOL INPUT SCHEMA")
    print(
        json.dumps(
            get_order_status.get_input_schema().model_json_schema(),
            indent=4
        )
    )

    print("\n4. VALID ORDER LOOKUP")

    result = get_order_status.invoke({
        "order_id": "1002"
    })

    print(json.dumps(result, indent=4))

    print("\n5. INVALID ORDER LOOKUP")

    result = get_order_status.invoke({
        "order_id": "9999"
    })

    print(json.dumps(result, indent=4))