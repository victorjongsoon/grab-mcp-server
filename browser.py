import json
import os
from typing import Awaitable, Callable, Optional

from agents import trace
from dotenv import load_dotenv
from browser_use import Agent, BrowserSession
from browser_use.browser.profile import BrowserProfile
from browser_use.llm.openai.chat import ChatOpenAI

load_dotenv()

# Persistent Chrome profile — stores login session so user only logs in once
PROFILE_DIR = os.path.abspath("./grab_browser_profile")

# Delivery details read from .env — set these before first use
GRAB_DELIVERY_ADDRESS = os.getenv("GRAB_DELIVERY_ADDRESS", "")
GRAB_DELIVERY_UNIT = os.getenv("GRAB_DELIVERY_UNIT", "")
GRAB_DRIVER_NOTE = os.getenv("GRAB_DRIVER_NOTE", "")

# OpenAI model used to drive the browser agent
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


def _make_llm() -> ChatOpenAI:
    return ChatOpenAI(model=OPENAI_MODEL)


def _make_browser() -> BrowserSession:
    profile = BrowserProfile(
        headless=False,           # keep visible so user can monitor / intervene
        user_data_dir=PROFILE_DIR,
        highlight_elements=True,  # draws bounding boxes on interactive elements
        interaction_highlight_duration=0.3,
        wait_between_actions=0.3,
        demo_mode=False,
        permissions=["geolocation"],
    )
    return BrowserSession(browser_profile=profile)


async def search_grab_food(
    search_term: str,
    on_step: Optional[Callable[..., Awaitable[None]]] = None,
) -> dict:
    """Search GrabFood for a food item and return structured results."""

    task = f"""
Follow these steps exactly on GrabFood Singapore:

1. Go to https://food.grab.com/sg/en/

2. The delivery address field should already be set. Click the green "Search" button.

3. You are now on the restaurants page. Click the "Search for a dish or a restaurant" search bar at the top, type "{search_term}", and press Enter.

4. Wait for the search results to load. Click on the FIRST restaurant card in the results.

5. You are now on the restaurant's menu page. Scroll through the menu to find items related to "{search_term}".

6. For up to 3 matching items, extract:
   - item_name
   - price (SGD, as shown on page e.g. "15.30")
   - restaurant_name (the heading at the top of the page)
   - restaurant_url (the current page URL)
   - description (the short text under the item name, or "" if none)

7. Return ONLY valid JSON in this exact format — no markdown, no extra text:
{{
  "results": [
    {{
      "item_name": "...",
      "price": "...",
      "restaurant_name": "...",
      "restaurant_url": "...",
      "description": "..."
    }}
  ],
  "total_found": <integer>
}}
"""

    browser = _make_browser()

    with trace("GrabFood search", metadata={"search_term": search_term}):
        try:
            agent = Agent(
                task=task,
                llm=_make_llm(),
                browser=browser,
                register_new_step_callback=on_step,
                register_done_callback=on_step,
            )
            history = await agent.run(max_steps=15)
            raw = history.final_result()
            try:
                return json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                return {"raw": raw, "results": [], "total_found": 0}
        finally:
            await browser.stop()


async def inspect_item_options(
    item_url: str,
    item_name: str,
    on_step: Optional[Callable[..., Awaitable[None]]] = None,
) -> dict:
    """Open an item's customization modal and return all available options without selecting anything."""

    task = f"""
1. Navigate to {item_url}
2. Find the menu item named "{item_name}" on the page and click on it to open the customization modal/dialog.
3. Once the modal is open, scroll through ALL sections to see every customization option.
4. DO NOT select, change, or click any options. DO NOT click "Add to Basket" or any other button.
5. Read every customization section (e.g. "Size", "Add-ons", "Drink", etc.).
6. For each section, list ALL available options and their extra cost (use "0.00" if no extra cost is shown).
7. Return ONLY valid JSON in this exact format — no markdown, no extra text:
{{
  "item_name": "...",
  "base_price": "...",
  "customization_sections": [
    {{
      "section_name": "...",
      "pick": "Pick 1",
      "options": [
        {{"name": "...", "price_extra": "0.00"}},
        {{"name": "...", "price_extra": "0.90"}}
      ]
    }}
  ]
}}
"""

    browser = _make_browser()

    with trace("GrabFood inspect_item", metadata={"item_name": item_name, "item_url": item_url}):
        try:
            agent = Agent(
                task=task,
                llm=_make_llm(),
                browser=browser,
                register_new_step_callback=on_step,
                register_done_callback=on_step,
            )
            history = await agent.run(max_steps=15)
            raw = history.final_result()
            try:
                return json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                return {"raw": raw, "customization_sections": []}
        finally:
            await browser.stop()


async def prepare_order_grab(
    item_url: str,
    item_name: str,
    customizations: dict,
    on_step: Optional[Callable[..., Awaitable[None]]] = None,
) -> str:
    """Select customizations, add item to cart, fill checkout details, and place the order."""

    # Build a human-readable list of selections for the agent prompt
    selections = "\n".join(
        [f'   - For "{section}": select "{choice}"' for section, choice in customizations.items()]
    )

    task = f"""
1. Navigate to {item_url}
2. Find the menu item named "{item_name}" and click on it to open the customization modal.
3. In the modal, make EXACTLY these selections (one per section):
{selections}
4. Click "Add to Basket" or "Add to Cart" at the bottom of the modal.
5. Click the basket/cart icon at the top of the page to open the basket panel, then click "Review Order" or "Checkout".
6. You should now be on the checkout page (https://food.grab.com/sg/en/checkout).
7. Fill in the delivery details carefully:
   - Click the Address field, clear it, type "{GRAB_DELIVERY_ADDRESS}", and select the matching autocomplete suggestion.
   - Click the Address details / unit field, clear any existing text, and type exactly "{GRAB_DELIVERY_UNIT}" (do not select any autocomplete).
   - Click the Note to driver field and type "{GRAB_DRIVER_NOTE}".
8. Click "Place Order" to confirm the purchase.
9. Wait for the confirmation screen and return a plain-text summary including:
   - Order confirmation number or status
   - Item name, quantity, and all selected customizations
   - Restaurant name
   - Delivery address and unit
   - Total charged (SGD)
"""

    browser = _make_browser()

    with trace("GrabFood prepare_order", metadata={"item_name": item_name, "item_url": item_url}):
        try:
            agent = Agent(
                task=task,
                llm=_make_llm(),
                browser=browser,
                register_new_step_callback=on_step,
                register_done_callback=on_step,
            )
            history = await agent.run(max_steps=25)
            return history.final_result() or "Order placed."
        finally:
            await browser.stop()
