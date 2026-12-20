"""Item-based collaborative filtering (lecture 1) on the All Recipes ratings.

Two dishes are neighbours when the same cooks liked both. For a user of the website we add up the
neighbours of the dishes the user liked. We compare dishes and not users, because the neighbours can be
computed once on a laptop: the website needs no ratings of other people and no training.

    python collaborative.py full.db        writes server_data/neighbours.npz

Similarity of two dishes, where n(a) is the number of cooks who liked a and n(a, b) the number who liked both:

    n(a, b) / sqrt(n(a) * n(b))  *  n(a, b) / (n(a, b) + 20)

The first part is the cosine similarity of the two columns of the user-item matrix. The second part is
significance weighting (exercise 1): a similarity based on two cooks counts less than one based on fifty.
"""

import sqlite3
import sys
from pathlib import Path

import numpy as np
from scipy import sparse

NEIGHBOURS_FILE = Path(__file__).resolve().parent / "server_data" / "neighbours.npz"
LIKED_FROM = 4  # a rating of 4 or 5 stars counts as "liked" (threshold-based binarization, exercise 9)
K = 150  # neighbours per dish; more is slightly better, but the file must stay small
SHRINK = 20  # significance weighting


def neighbours(likes):
    """Sparse matrix dish x dish with the K most similar dishes per row. likes: cooks x dishes, 1 = liked."""
    both = (likes.T @ likes).tocsr().astype(np.float32)
    n = np.maximum(both.diagonal(), 1)
    both.setdiag(0)
    both.eliminate_zeros()
    row = np.repeat(np.arange(both.shape[0]), np.diff(both.indptr))
    both.data *= both.data / (np.sqrt(n[row] * n[both.indices]) * (both.data + SHRINK))
    for start, end in zip(both.indptr, both.indptr[1:]):
        if end - start > K:
            values = both.data[start:end]
            values[np.argpartition(-values, K)[K:]] = 0
    both.eliminate_zeros()
    return both


def save(matrix, path=NEIGHBOURS_FILE):
    np.savez_compressed(
        path,
        indptr=matrix.indptr.astype(np.int32),
        indices=matrix.indices.astype(np.uint16),
        similarity=matrix.data.astype(np.float16),
    )


def load(n_dishes, path=NEIGHBOURS_FILE):
    """The neighbours, or an empty matrix if the file is missing or belongs to other recipes."""
    if path.exists():
        with np.load(path) as f:
            if len(f["indptr"]) == n_dishes + 1:
                data = f["similarity"].astype(np.float32), f["indices"].astype(np.int32), f["indptr"]
                return sparse.csr_matrix(data, shape=(n_dishes, n_dishes))
    return sparse.csr_matrix((n_dishes, n_dishes), dtype=np.float32)


def main():
    if len(sys.argv) != 2 or not Path(sys.argv[1]).exists():
        sys.exit(__doc__)
    conn = sqlite3.connect(sys.argv[1])
    dish = {rid: i for i, (rid,) in enumerate(conn.execute("SELECT recipe_id FROM recipes ORDER BY recipe_id"))}
    pairs = conn.execute(
        "SELECT user_id, recipe_id FROM ratings WHERE source = 'allrecipes' AND rating >= ?", (LIKED_FROM,)
    ).fetchall()
    conn.close()
    cooks, dishes = np.array([(user, dish[recipe]) for user, recipe in pairs]).T
    likes = sparse.csr_matrix((np.ones(len(pairs), np.float32), (cooks, dishes)), shape=(cooks.max() + 1, len(dish)))
    matrix = neighbours(likes)
    save(matrix)
    with_neighbours = int((np.diff(matrix.indptr) > 0).sum())
    print(f"{len(pairs):,} likes, {with_neighbours:,} of {len(dish):,} dishes have neighbours")
    print(f"{NEIGHBOURS_FILE}: {NEIGHBOURS_FILE.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
