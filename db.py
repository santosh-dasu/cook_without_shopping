"""Database helpers shared by the server and the import script: connection, first start, ingredient names."""

import logging
import lzma
import os
import re
import shutil
import sqlite3
import threading
from pathlib import Path

import food_rules
import seed_data as seed

log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "schema.sql"
# Recipes and knowledge base, compressed, part of the repository (made by make_server_data.py).
PACKED_DB = BASE_DIR / "server_data" / "recipes.db.xz"

# The server sets RECSYS_DATA_DIR. On a laptop the database goes into ./data.
DATA_DIR = Path(os.environ.get("RECSYS_DATA_DIR", BASE_DIR / "data"))
# CWS_DB points to another database file, for tests and for the evaluation.
CUSTOM_DB = os.environ.get("CWS_DB")
# Raise this when server_data/recipes.db.xz changes; an older database is then put aside and unpacked again.
DATA_VERSION = 3
DB_PATH = Path(CUSTOM_DB) if CUSTOM_DB else DATA_DIR / "cook_without_shopping.db"

_setup_lock = threading.Lock()
_ready = False


def ensure_ready():
    """First start: unpack the recipes into the data directory. Later starts: use the existing
    database, which also holds the users' data, and add tables that are new in schema.sql."""
    global _ready
    with _setup_lock:
        if _ready:
            return
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        if not CUSTOM_DB:
            if DB_PATH.exists() and _version(DB_PATH) != DATA_VERSION:
                log.warning("The database is from an older version. It is kept as %s", DB_PATH.with_suffix(".old.db"))
                os.replace(DB_PATH, DB_PATH.with_suffix(".old.db"))
            if not DB_PATH.exists():
                log.info("First start: unpacking the recipe database to %s", DB_PATH)
                unpack(DB_PATH)
        conn = _open(DB_PATH)
        conn.execute("PRAGMA journal_mode = WAL")  # reading is possible while another request writes
        create_schema(conn)
        conn.close()
        _ready = True


def unpack(target):
    tmp = target.with_suffix(".tmp")
    with lzma.open(PACKED_DB, "rb") as src, open(tmp, "wb") as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
    os.replace(tmp, target)  # a half-written file can never become the database


def _version(path):
    conn = _open(path)
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    conn.close()
    return version


def connect(path=None):
    """Open the database. Rows behave like dicts: row["name"]."""
    if path is None and not _ready:
        ensure_ready()
    return _open(path or DB_PATH)


def _open(path):
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn):
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.execute(f"PRAGMA user_version = {DATA_VERSION}")


# ------------------------------------------------------------ ingredients


def singular(word):
    """Very small plural -> singular rule: tomatoes -> tomato, onions -> onion."""
    if word.endswith("leaves"):
        return word[:-3] + "f"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is")) and len(word) > 3:
        return word[:-1]
    return word


def normalize_name(text):
    """Lower-case, single spaces, singular last word. 'Red  Onions ' -> 'red onion'."""
    text = re.sub(r"\s+", " ", str(text).strip().lower())
    if not text:
        return text
    words = text.split(" ")
    words[-1] = singular(words[-1])
    return " ".join(words)


def resolve_ingredient(conn, text, create=False):
    """ingredient_id for a name typed by a user or found in a recipe: first the synonyms, then the names.

    Unknown names return None, or become a new ingredient with create=True (only during the import).
    """
    raw = re.sub(r"\s+", " ", str(text).strip().lower())
    if not raw:
        return None
    name = normalize_name(raw)
    for query, candidates in (
        ("SELECT ingredient_id FROM ingredient_synonyms WHERE alias = ?", (raw, name)),
        ("SELECT ingredient_id FROM ingredients WHERE name = ?", (name,)),
    ):
        for candidate in candidates:
            row = conn.execute(query, (candidate,)).fetchone()
            if row:
                return row["ingredient_id"]
    if not create:
        for plural, ending in (("ies", "y"), ("es", ""), ("s", "")):  # strawberries, radishes, zucchinis
            if raw.endswith(plural) and (found := resolve_ingredient(conn, raw.removesuffix(plural) + ending)):
                return found
        return None
    return conn.execute("INSERT INTO ingredients (name, display_name) VALUES (?, ?)", (name, raw)).lastrowid


# ------------------------------------------------- ingredient knowledge


def covers(general, specific, descriptors, cuts, false_friends):
    """Does the general name cover the specific one? See seed_data.DESCRIPTORS."""
    if general == specific:
        return True
    if specific in false_friends:
        return False
    g, s = general.split(" "), specific.split(" ")
    for start in range(len(s) - len(g) + 1):
        if s[start : start + len(g)] == g:
            before, after = s[:start], s[start + len(g) :]
            if all(w in descriptors for w in before) and all(singular(w) in cuts for w in after):
                return True
    return False


def build_ingredient_knowledge(conn):
    """Fill ingredient_families, ingredient_parts, aisle_rules, ingredient_flags and recipe_flags from the rule files.

    Runs at the end of the import.
    """
    names = {r["name"]: r["ingredient_id"] for r in conn.execute("SELECT ingredient_id, name FROM ingredients")}
    fam, parts = [], []
    for specific, sid in names.items():
        words = specific.split(" ")
        # every contiguous run of words that is itself a known ingredient is a candidate
        for i in range(len(words)):
            for j in range(i + 1, len(words) + 1):
                general = " ".join(words[i:j])
                gid = names.get(general)
                if gid and gid != sid and covers(general, specific, seed.DESCRIPTORS, seed.CUTS, seed.FALSE_FRIENDS):
                    fam.append((gid, sid))
        for general, specifics in seed.EXTRA_FAMILIES.items():
            if specific in specifics and general in names:
                fam.append((names[general], sid))
        if " and " in specific:
            ids = [names.get(normalize_name(p)) for p in specific.split(" and ")]
            if all(ids):
                parts += [(sid, pid) for pid in ids]
    with conn:
        conn.execute("DELETE FROM ingredient_families")
        conn.execute("DELETE FROM ingredient_parts")
        conn.execute("DELETE FROM aisle_rules")
        conn.execute("DELETE FROM ingredient_flags")
        conn.executemany(
            "INSERT INTO ingredient_flags VALUES (?, ?, ?)",
            [(iid, flag, level) for name, iid in names.items() for flag, level in food_rules.flags_for(name)],
        )
        conn.executemany("INSERT OR IGNORE INTO ingredient_families VALUES (?, ?)", fam)
        conn.executemany("INSERT OR IGNORE INTO ingredient_parts VALUES (?, ?)", parts)
        conn.execute("DELETE FROM recipe_flags")
        conn.executemany(
            "INSERT INTO recipe_flags VALUES (?, ?)",
            [
                (rid, flag)
                for rid, name in conn.execute("SELECT recipe_id, name FROM recipes").fetchall()
                for flag, level in food_rules.flags_for(normalize_name(name))
                if level == 2
            ],
        )
        prio = 0
        for aisle, keywords in seed.AISLE_RULES:
            for kw in keywords.split():
                prio += 1
                conn.execute("INSERT OR IGNORE INTO aisle_rules VALUES (?, ?, ?)", (kw.replace("_", " "), aisle, prio))
    return len(fam), len(parts)


def load_aisle_rules(conn):
    return [
        (r["keyword"], r["aisle"]) for r in conn.execute("SELECT keyword, aisle FROM aisle_rules ORDER BY priority")
    ]


def aisle_for(name, rules):
    """Shop aisle for an ingredient name, using the keyword rules."""
    text = " " + " ".join(singular(w) for w in re.findall(r"[a-z]+", name.lower())) + " "
    for keyword, aisle in rules:
        if f" {keyword} " in text:
            return aisle
    return "Other"
