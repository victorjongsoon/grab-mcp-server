#!/usr/bin/env python3
import json

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP, Context

from browser import search_grab_food, inspect_item_options, prepare_order_grab

load_dotenv()

mcp = FastMCP("grab-mcp-server")


@mcp.tool()
async def search_item(search_term: str, context: Context) -> str:
    """Search for a food item on GrabFood near you. Returns results directly when done."""
    step_count = 0

    async def step_handler(*args, **kwargs):
        nonlocal step_count
        step_count += 1
        await context.info(f"Browser step {step_count} completed")
        await context.report_progress(step_count)

    try:
        data = await search_grab_food(search_term, on_step=step_handler)
        return json.dumps(data, indent=2)
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
async def inspect_item(item_url: str, item_name: str, context: Context) -> str:
    """
    Open a GrabFood item's customization modal and return all available options
    WITHOUT selecting anything or adding to cart.
    Call this BEFORE prepare_order so you can present options to the user and collect their choices.

    Args:
        item_url: The restaurant page URL containing the item.
        item_name: Human-readable name of the item to inspect.
    """
    step_count = 0

    async def step_handler(*args, **kwargs):
        nonlocal step_count
        step_count += 1
        await context.info(f"Inspect step {step_count} completed")
        await context.report_progress(step_count)

    try:
        data = await inspect_item_options(item_url, item_name, on_step=step_handler)
        return json.dumps(data, indent=2)
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
async def prepare_order(
    item_url: str,
    item_name: str,
    customizations_json: str,
    context: Context,
) -> str:
    """
    Add a GrabFood item to cart with specific customizations, fill in delivery details,
    and place the order immediately. Returns the order confirmation when done.

    You MUST call inspect_item first, present the options to the user, collect their
    choices for EVERY customization section, then pass them here.

    Args:
        item_url: The restaurant page URL containing the item.
        item_name: Human-readable name of the item to add.
        customizations_json: JSON object mapping each section name to the user's chosen option.
            Example: {{"First Chicken Flavour": "1pc Spicy", "My Side": "Regular Mashed Potatoes"}}
    """
    try:
        customizations = json.loads(customizations_json)
    except (json.JSONDecodeError, TypeError):
        return "Error: customizations_json must be a valid JSON object string."

    step_count = 0

    async def step_handler(*args, **kwargs):
        nonlocal step_count
        step_count += 1
        await context.info(f"Order step {step_count} completed")
        await context.report_progress(step_count)

    try:
        return await prepare_order_grab(item_url, item_name, customizations, on_step=step_handler)
    except Exception as e:
        return f"Error: {e}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
