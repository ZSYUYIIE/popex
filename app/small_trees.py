"""Small decision trees kept as plain numbers in a JSON file, evaluated with NumPy.

Used by the models PopEx trains itself (drum voices, melody line), so that the
app needs no machine-learning library to run them.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np

Trees = tuple[float, list[tuple[np.ndarray, ...]]]


def load_trees(saved: Mapping[str, Any]) -> Trees:
    """Read ``base`` and ``trees``; each tree is (feature, threshold, left, right, value)."""
    return (
        float(saved["base"]),
        [
            tuple(np.array(column, dtype=float if index in (1, 4) else int) for index, column in enumerate(tree))
            for tree in saved["trees"]
        ],
    )


def probabilities(trees: Trees, rows: np.ndarray) -> np.ndarray:
    """Return one probability per row."""
    base, parts = trees
    score = np.full(len(rows), base)
    for feature, threshold, left, right, value in parts:
        node = np.zeros(len(rows), dtype=int)
        while (inner := left[node] >= 0).any():
            goes_left = rows[np.arange(len(rows)), feature[node]] <= threshold[node]
            node = np.where(inner, np.where(goes_left, left[node], right[node]), node)
        score += value[node]
    return 1.0 / (1.0 + np.exp(-score))


def dump_trees(model: Any) -> dict[str, Any]:
    """Write a fitted scikit-learn ``HistGradientBoostingClassifier`` the way ``load_trees`` reads it."""
    trees = []
    for (tree,) in model._predictors:
        nodes = tree.nodes
        leaf = nodes["is_leaf"].astype(bool)
        trees.append(
            [
                np.where(leaf, 0, nodes["feature_idx"]).tolist(),
                [round(float(value), 5) for value in np.where(leaf, 0, nodes["num_threshold"])],
                np.where(leaf, -1, nodes["left"].astype(int)).tolist(),
                np.where(leaf, -1, nodes["right"].astype(int)).tolist(),
                [round(float(value), 5) for value in np.where(leaf, nodes["value"], 0)],
            ]
        )
    return {"base": round(float(model._baseline_prediction.item()), 5), "trees": trees}


__all__ = ["Trees", "dump_trees", "load_trees", "probabilities"]
