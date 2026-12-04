RIOT_CHAMPION_NAMES = {
    "wukong": "monkeyking",
    "nunuwillump": "nunu",
    "renataglasc": "renata",
}


def riot_champion_key(champion_name: str) -> str:
    letters_only = "".join(ch for ch in champion_name.lower() if ch.isalnum())
    return RIOT_CHAMPION_NAMES.get(letters_only, letters_only)
