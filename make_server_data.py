"""Make server_data/recipes.db.xz, the recipe database that is part of the repository.

    python make_server_data.py path/to/full.db

It copies recipes, ingredients, steps and the knowledge base from a full database.
It leaves out accounts, logs and the 1 million single ratings (the website only needs
the average per recipe), so the file stays small. Raise DATA_VERSION in db.py afterwards.
"""

import lzma
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import db

TABLES = [
    "ingredients",
    "recipes",
    "recipe_ingredients",
    "recipe_steps",
    "ingredient_synonyms",
    "ingredient_substitutes",
]


def main():
    if len(sys.argv) != 2 or not Path(sys.argv[1]).exists():
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as folder:
        small = Path(folder) / "recipes.db"
        conn = sqlite3.connect(small)
        conn.row_factory = sqlite3.Row
        db.create_schema(conn)
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("ATTACH ? AS src", (str(Path(sys.argv[1]).resolve()),))
        with conn:
            for table in TABLES:
                cols = ", ".join(r["name"] for r in conn.execute(f"PRAGMA main.table_info({table})"))
                conn.execute(f"INSERT INTO main.{table} ({cols}) SELECT {cols} FROM src.{table} ORDER BY rowid")
        conn.execute("DETACH src")
        db.build_ingredient_knowledge(conn)
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
        for name in ("idx_ri_ingredient", "idx_fam_specific"):  # smaller file; schema.sql makes them again
            conn.execute(f"DROP INDEX IF EXISTS {name}")
        conn.execute("VACUUM")
        for table in TABLES + ["users", "ratings"]:
            print(f"  {table:24s}", conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        conn.close()
        db.PACKED_DB.parent.mkdir(exist_ok=True)
        with open(small, "rb") as src, lzma.open(db.PACKED_DB, "wb", preset=6) as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
        print(
            f"{db.PACKED_DB}: {db.PACKED_DB.stat().st_size / 1e6:.1f} MB, unpacked {small.stat().st_size / 1e6:.1f} MB"
        )


if __name__ == "__main__":
    main()
