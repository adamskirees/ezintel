"""Popular games and their official websites, for the Game Status search."""

from __future__ import annotations

import difflib

from ezintel.checks import clean_domain

GAMES = {
    "Roblox": "https://www.roblox.com",
    "Fortnite": "https://www.fortnite.com",
    "Epic Games": "https://www.epicgames.com",
    "Discord": "https://discord.com",
    "Minecraft": "https://www.minecraft.net",
    "Hypixel (Minecraft server)": "https://hypixel.net",
    "Steam": "https://store.steampowered.com",
    "Xbox": "https://www.xbox.com",
    "PlayStation Network": "https://www.playstation.com",
    "Nintendo": "https://www.nintendo.com",
    "Valorant": "https://playvalorant.com",
    "League of Legends": "https://www.leagueoflegends.com",
    "Call of Duty": "https://www.callofduty.com",
    "Apex Legends": "https://www.ea.com/games/apex-legends",
    "EA": "https://www.ea.com",
    "EA Sports FC": "https://www.ea.com/games/ea-sports-fc",
    "Overwatch 2": "https://overwatch.blizzard.com",
    "Battle.net": "https://battle.net",
    "World of Warcraft": "https://worldofwarcraft.blizzard.com",
    "Counter-Strike 2": "https://www.counter-strike.net",
    "Dota 2": "https://www.dota2.com",
    "GTA Online (Rockstar)": "https://www.rockstargames.com",
    "Rocket League": "https://www.rocketleague.com",
    "Fall Guys": "https://www.fallguys.com",
    "Among Us": "https://www.innersloth.com",
    "Clash of Clans": "https://clashofclans.com",
    "Clash Royale": "https://clashroyale.com",
    "Brawl Stars": "https://brawlstars.com",
    "Pokemon GO": "https://pokemongolive.com",
    "Genshin Impact": "https://genshin.hoyoverse.com",
    "Destiny 2": "https://www.bungie.net",
    "Rainbow Six Siege (Ubisoft)": "https://www.ubisoft.com",
    "PUBG": "https://pubg.com",
    "Free Fire": "https://ff.garena.com",
    "Twitch": "https://www.twitch.tv",
}

ALIASES = {
    "cod": "Call of Duty", "warzone": "Call of Duty", "lol": "League of Legends", "league": "League of Legends",
    "gta": "GTA Online (Rockstar)", "gta 5": "GTA Online (Rockstar)", "gta online": "GTA Online (Rockstar)",
    "cs2": "Counter-Strike 2", "csgo": "Counter-Strike 2", "cs": "Counter-Strike 2", "counter strike": "Counter-Strike 2",
    "wow": "World of Warcraft", "psn": "PlayStation Network", "playstation": "PlayStation Network", "ps5": "PlayStation Network",
    "r6": "Rainbow Six Siege (Ubisoft)", "rainbow six": "Rainbow Six Siege (Ubisoft)", "ubisoft": "Rainbow Six Siege (Ubisoft)",
    "fifa": "EA Sports FC", "fc 25": "EA Sports FC", "fc": "EA Sports FC", "apex": "Apex Legends",
    "overwatch": "Overwatch 2", "blizzard": "Battle.net", "hypixel": "Hypixel (Minecraft server)",
    "pokemon": "Pokemon GO", "pokémon go": "Pokemon GO", "genshin": "Genshin Impact", "destiny": "Destiny 2",
    "nintendo switch": "Nintendo", "switch": "Nintendo", "xbox live": "Xbox", "fortnite": "Fortnite",
    "epic": "Epic Games", "rockstar": "GTA Online (Rockstar)", "valo": "Valorant",
}

POPULAR = ["Roblox", "Fortnite", "Discord", "Minecraft"]


def find_game(query: str) -> tuple[tuple[str, str] | None, list[str]]:
    """Return ((name, url) or None, suggestions). Accepts a game name, nickname or a website."""
    q = (query or "").strip()
    if not q:
        return None, []
    low = q.lower()
    names = {n.lower(): n for n in GAMES}
    if low in names:
        n = names[low]
        return (n, GAMES[n]), []
    if low in ALIASES:
        n = ALIASES[low]
        return (n, GAMES[n]), []
    starts = [n for l, n in names.items() if l.startswith(low) or low in l.split(" (")[0]]
    if len(starts) == 1:
        return (starts[0], GAMES[starts[0]]), []
    if "." in q and " " not in q:  # looks like a website
        d = clean_domain(q)
        return (d, f"https://{d}"), []
    close = difflib.get_close_matches(low, list(names) + list(ALIASES), n=4, cutoff=0.6)
    suggestions = list(dict.fromkeys(names.get(c) or ALIASES[c] for c in close)) or starts[:4]
    if len(suggestions) == 1 and close:
        n = suggestions[0]
        return (n, GAMES[n]), []
    return None, suggestions
