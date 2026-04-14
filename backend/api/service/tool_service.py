"""
Tool service — CRUD for tool configurations + tool instantiation registry.

TOOL_REGISTRY defines all supported agno tool types. Each entry maps a
tool_type key (stored in MongoDB) to the label, description, config schema,
and the factory function that instantiates the agno tool class.
"""

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status

from db import get_db
from ..schema.tool import ToolCreate, ToolUpdate


# ---------------------------------------------------------------------------
# Tool registry — all supported agno tool types
# ---------------------------------------------------------------------------

TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "duckduckgo": {
        "label": "DuckDuckGo Search",
        "description": "Web search using DuckDuckGo — good for recent news and general queries.",
        "config_schema": {},
    },
    "yfinance": {
        "label": "Yahoo Finance",
        "description": "Stock prices, analyst recommendations, company info, and financial data.",
        "config_schema": {
            "stock_price": {"type": "bool", "default": True, "label": "Stock Price"},
            "analyst_recommendations": {"type": "bool", "default": True, "label": "Analyst Recommendations"},
            "company_info": {"type": "bool", "default": True, "label": "Company Info"},
            "stock_fundamentals": {"type": "bool", "default": False, "label": "Stock Fundamentals"},
        },
    },
    "wikipedia": {
        "label": "Wikipedia",
        "description": "Search and read Wikipedia articles for factual background information.",
        "config_schema": {},
    },
    "arxiv": {
        "label": "ArXiv",
        "description": "Search and retrieve academic papers from arXiv.",
        "config_schema": {},
    },
    "calculator": {
        "label": "Calculator",
        "description": "Perform mathematical calculations.",
        "config_schema": {},
    },
    "newspaper4k": {
        "label": "Newspaper4k",
        "description": "Read and extract text from news articles and web pages.",
        "config_schema": {},
    },
    "pubmed": {
        "label": "PubMed",
        "description": "Search biomedical literature from the PubMed database.",
        "config_schema": {},
    },
    "hackernews": {
        "label": "Hacker News",
        "description": "Read top stories and comments from Hacker News.",
        "config_schema": {},
    },
}


def get_available_tool_types() -> list[dict]:
    return [
        {
            "tool_type": key,
            "label": info["label"],
            "description": info["description"],
            "config_schema": info["config_schema"],
        }
        for key, info in TOOL_REGISTRY.items()
    ]


def instantiate_tool(tool_doc: dict):
    """
    Given a tool document from MongoDB, import and instantiate the corresponding
    agno tool class. Returns None if the tool_type is unknown.
    """
    tool_type = tool_doc.get("tool_type", "")
    config = tool_doc.get("config") or {}

    if tool_type == "duckduckgo":
        from agno.tools.duckduckgo import DuckDuckGoTools
        return DuckDuckGoTools()

    if tool_type == "yfinance":
        from agno.tools.yfinance import YFinanceTools
        return YFinanceTools(
            stock_price=config.get("stock_price", True),
            analyst_recommendations=config.get("analyst_recommendations", True),
            company_info=config.get("company_info", True),
            stock_fundamentals=config.get("stock_fundamentals", False),
        )

    if tool_type == "wikipedia":
        from agno.tools.wikipedia import WikipediaTools
        return WikipediaTools()

    if tool_type == "arxiv":
        from agno.tools.arxiv import ArxivTools
        return ArxivTools()

    if tool_type == "calculator":
        from agno.tools.calculator import CalculatorTools
        return CalculatorTools()

    if tool_type == "newspaper4k":
        from agno.tools.newspaper4k import Newspaper4kTools
        return Newspaper4kTools()

    if tool_type == "pubmed":
        from agno.tools.pubmed import PubmedTools
        return PubmedTools()

    if tool_type == "hackernews":
        from agno.tools.hackernews import HackerNewsTools
        return HackerNewsTools()

    return None


def instantiate_tools(tool_docs: list[dict]) -> list:
    """Instantiate all tools from a list of tool documents. Skips unknown types."""
    tools = []
    for doc in tool_docs:
        tool = instantiate_tool(doc)
        if tool is not None:
            tools.append(tool)
    return tools


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


def _oid(v: str) -> ObjectId:
    try:
        return ObjectId(v)
    except (InvalidId, Exception):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid id: {v}")


def _serialize(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc


async def create_tool(payload: ToolCreate) -> dict:
    if payload.tool_type not in TOOL_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown tool_type '{payload.tool_type}'. Available: {list(TOOL_REGISTRY)}",
        )
    col = get_db()["tools"]
    doc = {**payload.model_dump(), "created_at": datetime.now(timezone.utc)}
    result = await col.insert_one(doc)
    created = await col.find_one({"_id": result.inserted_id})
    return _serialize(created)


async def list_tools() -> list:
    col = get_db()["tools"]
    return [_serialize(doc) async for doc in col.find()]


async def get_tool(tool_id: str) -> dict:
    col = get_db()["tools"]
    doc = await col.find_one({"_id": _oid(tool_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found")
    return _serialize(doc)


async def update_tool(tool_id: str, payload: ToolUpdate) -> dict:
    col = get_db()["tools"]
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    result = await col.update_one({"_id": _oid(tool_id)}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found")
    updated = await col.find_one({"_id": _oid(tool_id)})
    return _serialize(updated)


async def delete_tool(tool_id: str) -> None:
    col = get_db()["tools"]
    result = await col.delete_one({"_id": _oid(tool_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found")
