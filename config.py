"""Configuration, Mage rank tiers, and trivia constants."""

TRIVIA_TIMEOUT = 25.0  # Seconds to answer a question
TRIVIA_COOLDOWN = 5    # Seconds between /trivia uses per player

# Boot.dev-inspired Mage rank ladder: (min_points, rank_title, emoji, badge_color)
MAGE_RANKS = [
    (0,    "Novice Apprentice",   "🕯️", 0x95A5A6),
    (15,    "Code Acolyte",        "📜", 0x3498DB),
    (30,   "Junior Conjurer",     "🔮", 0x2ECC71),
    (60,   "Spellweaver",         "✨", 0x1ABC9C),
    (120,   "Runesmith",           "⚒️", 0xF1C40F),
    (240,   "Arcane Scholar",      "📘", 0xE67E22),
    (480,  "Battle Mage",         "⚡", 0xE74C3C),
    (960,  "High Sorcerer",       "🧙", 0x9B59B6),
    (1920,  "Grand Thaumaturge",   "🌌", 0x8E44AD),
    (4000,  "Archmage",            "👑", 0xF39C12),
]

# Available trivia subjects mapped to filenames in data/trivia/<key>.json
TOPICS = {
    "python": {
        "label": "Python",
        "emoji": "🐍",
        "description": "Syntax, data structures, OOP, async, and standard library",
    },
    "git": {
        "label": "Git & Version Control",
        "emoji": "🌿",
        "description": "Branching, rebasing, staging, commits, and history",
    },
    "linux": {
        "label": "Linux & Shell",
        "emoji": "🐧",
        "description": "CLI utilities, permissions, pipes, processes, and filesystem",
    },
    "sql": {
        "label": "SQL & Databases",
        "emoji": "🗄️",
        "description": "SELECT queries, JOINs, indexes, normalization, and transactions",
    },
    "http": {
        "label": "HTTP & Web APIs",
        "emoji": "🌐",
        "description": "Status codes, methods, headers, REST, and authentication",
    },
    "dsa": {
        "label": "Data Structures & Algorithms",
        "emoji": "🧠",
        "description": "Big-O complexity, trees, graphs, sorting, and hash maps",
    },
    "javascript": {
        "label": "JavaScript",
        "emoji": "🟨",
        "description": "Closures, promises, event loop, DOM, and ES6+ features",
    },
    "c": {
        "label": "C & Memory",
        "emoji": "⚙️",
        "description": "Pointers, stack vs. heap, structs, and manual memory management",
    },
}

DEFAULT_TOPICS = list(TOPICS.keys())
