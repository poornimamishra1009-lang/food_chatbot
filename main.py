# Author: Dhaval Patel. Codebasics YouTube Channel (Modified + Fixed)

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import db_helper
import generic_helper

app = FastAPI()

inprogress_orders = {}


@app.post("/")
async def handle_request(request: Request):
    payload = await request.json()

    # ---------- SAFE INTENT EXTRACTION ----------
    raw_intent = payload['queryResult']['intent']['displayName']
    intent = raw_intent.lower().strip()

    print("RAW INTENT:", repr(raw_intent))
    print("NORMALIZED:", intent)

    parameters = payload['queryResult'].get('parameters', {})
    output_contexts = payload['queryResult'].get('outputContexts', [])
    session_id = generic_helper.extract_session_id(output_contexts[0]["name"])

    # ---------- SMART INTENT MATCHING ----------
    if "order.add" in intent:
        return add_to_order(parameters, session_id)

    elif "order-remove" in intent or "order.remove" in intent:
        return remove_from_order(parameters, session_id)

    elif "order-complete" in intent or "order.complete" in intent:
        return complete_order(parameters, session_id)

    elif "track.order" in intent or "track-order" in intent:
        return track_order(parameters, session_id)

    else:
        return JSONResponse(content={
            "fulfillmentText": f"No handler found for intent: {raw_intent}"
        })


# ---------------- DATABASE SAVE ----------------
def save_to_db(order: dict):
    next_order_id = db_helper.get_next_order_id()

    for food_item, quantity in order.items():
        rcode = db_helper.insert_order_item(
            food_item,
            quantity,
            next_order_id
        )

        if rcode == -1:
            return -1

    db_helper.insert_order_tracking(next_order_id, "in progress")

    return next_order_id


# ---------------- COMPLETE ORDER ----------------
def complete_order(parameters: dict, session_id: str):
    if session_id not in inprogress_orders:
        fulfillment_text = "I'm having trouble finding your order. Please place a new order."

    else:
        order = inprogress_orders[session_id]
        order_id = save_to_db(order)

        if order_id == -1:
            fulfillment_text = "Sorry, I couldn't process your order due to a backend error. Please try again."

        else:
            order_total = db_helper.get_total_order_price(order_id)

            fulfillment_text = (
                f"Awesome. Your order has been placed! "
                f"Order id: {order_id}. "
                f"Total: {order_total}. Pay on delivery."
            )

        del inprogress_orders[session_id]

    return JSONResponse(content={"fulfillmentText": fulfillment_text})


# ---------------- ADD ITEM ----------------
def add_to_order(parameters: dict, session_id: str):
    food_items = parameters.get("food-item", [])
    quantities = parameters.get("number", [])

    if len(food_items) != len(quantities):
        fulfillment_text = "Please clearly specify food items and quantities."

    else:
        new_food_dict = dict(zip(food_items, quantities))

        if session_id in inprogress_orders:
            inprogress_orders[session_id].update(new_food_dict)
        else:
            inprogress_orders[session_id] = new_food_dict

        order_str = generic_helper.get_str_from_food_dict(inprogress_orders[session_id])
        fulfillment_text = f"So far you have: {order_str}. Anything else?"

    return JSONResponse(content={"fulfillmentText": fulfillment_text})


# ---------------- REMOVE ITEM ----------------
def remove_from_order(parameters: dict, session_id: str):

    if session_id not in inprogress_orders:
        return JSONResponse(content={
            "fulfillmentText": "I can't find your order. Please start a new one."
        })

    food_items = parameters.get("food-item", [])
    current_order = inprogress_orders[session_id]

    removed = []
    not_found = []

    for item in food_items:
        if item in current_order:
            removed.append(item)
            del current_order[item]
        else:
            not_found.append(item)

    fulfillment_text = ""

    if removed:
        fulfillment_text += f"Removed {', '.join(removed)}. "

    if not_found:
        fulfillment_text += f"Items not found: {', '.join(not_found)}. "

    if not current_order:
        fulfillment_text += "Your order is empty."
    else:
        order_str = generic_helper.get_str_from_food_dict(current_order)
        fulfillment_text += f"Remaining order: {order_str}"

    return JSONResponse(content={"fulfillmentText": fulfillment_text})


# ---------------- TRACK ORDER ----------------
def track_order(parameters: dict, session_id: str):

    order_id = parameters.get("number") or parameters.get("order_id")

    if not order_id:
        return JSONResponse(content={
            "fulfillmentText": "Please provide your order id."
        })

    order_id = int(order_id)
    status = db_helper.get_order_status(order_id)

    if status:
        fulfillment_text = f"Order {order_id} status: {status}"
    else:
        fulfillment_text = f"No order found with id {order_id}"

    return JSONResponse(content={"fulfillmentText": fulfillment_text})