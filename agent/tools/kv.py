"""Per-chat persistent key-value memory tools backed by DynamoDB strata-kv."""

import time
from typing import Any, Callable
import boto3

from strands import tool

from agent.tools.budget import TaskBudget


def make_kv_tools(
    chat_id: str,
    table_name: str,
    budget: TaskBudget,
    ddb_table: Any = None,
    region: str = "us-west-2",
) -> list[Callable]:
    """Create kv_get and kv_set Strands tools scoped to `chat_id`."""
    tbl = ddb_table or boto3.resource("dynamodb", region_name=region).Table(table_name)

    @tool
    @budget.enforce
    def kv_get(key: str) -> str:
        """Read a previously stored value for `key` in this chat's memory.

        Args:
            key: Short identifier key (e.g. 'light_price').
        """
        resp = tbl.get_item(Key={"chat_id": str(chat_id), "key": key})
        item = resp.get("Item")
        if not item:
            return f"NOT_FOUND: {key}"
        return str(item.get("value", ""))

    @tool
    @budget.enforce
    def kv_set(key: str, value: str) -> str:
        """Store or overwrite a string `value` under `key` in this chat's memory.

        Args:
            key: Short identifier key (e.g. 'light_price').
            value: String value to persist across runs.
        """
        tbl.put_item(
            Item={
                "chat_id": str(chat_id),
                "key": key,
                "value": str(value),
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
        return f"Saved {key}={value}"

    return [kv_get, kv_set]
