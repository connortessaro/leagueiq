import json

SUMMONERS_RIFT_MAP_ID = "11"


def format_item_catalog(item_json: dict) -> list[dict]:
    return [
        {
            "item_id": int(item_id),
            "name": item["name"],
            "total_gold": item["gold"]["total"],
            "tags": json.dumps(item["tags"]),
            "builds_into_count": len(item.get("into", [])),
            "depth": item.get("depth"),
            "version": item_json["version"],
        }
        for item_id, item in item_json["data"].items()
        if item["maps"].get(SUMMONERS_RIFT_MAP_ID)
    ]
