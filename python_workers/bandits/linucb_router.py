"""
Numerically stable Disjoint LinUCB Contextual Bandit (arXiv:2506.17670)
with knapsack cost penalty and JSON state persistence.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict

import numpy as np


@dataclass
class LinUCBArm:
    name: str
    cost_usd: float
    d: int
    A: np.ndarray = field(init=False)
    b: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        self.A = np.eye(self.d, dtype=np.float64)
        self.b = np.zeros((self.d, 1), dtype=np.float64)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "cost_usd": self.cost_usd,
            "d": self.d,
            "A": self.A.tolist(),
            "b": self.b.tolist(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LinUCBArm":
        arm = cls(name=data["name"], cost_usd=float(data["cost_usd"]), d=int(data["d"]))
        arm.A = np.array(data["A"], dtype=np.float64)
        arm.b = np.array(data["b"], dtype=np.float64)
        return arm


class LinUCBContextualBandit:
    """
    Disjoint LinUCB contextual bandit with knapsack cost penalty.
    Used for:
      1. Routing prompts across models (Gemini 2.5 Flash-Lite, Mistral.rs, Claude 3.7 Sonnet).
      2. Allocating daily posting slots across YouTube / Instagram hook formulas.
    """

    def __init__(self, dimension: int = 16, alpha: float = 0.8, cost_weight: float = 0.15) -> None:
        if dimension <= 0:
            raise ValueError("dimension must be positive")
        self.d = dimension
        self.alpha = float(alpha)
        self.cost_weight = float(cost_weight)
        self.arms: Dict[str, LinUCBArm] = {}

    def register_arm(self, name: str, cost_usd: float = 0.0) -> None:
        if cost_usd < 0.0:
            raise ValueError("cost_usd must be non-negative")
        self.arms[name] = LinUCBArm(name=name, cost_usd=float(cost_usd), d=self.d)

    def _validate_x(self, context_vector: np.ndarray) -> np.ndarray:
        arr = np.asarray(context_vector, dtype=np.float64)
        if arr.size != self.d:
            raise ValueError(f"Expected context vector of length {self.d}, got {arr.size}")
        if not np.all(np.isfinite(arr)):
            raise ValueError("context_vector contains NaN or Inf")
        return arr.reshape((self.d, 1))

    def select_arm(self, context_vector: np.ndarray, max_budget_usd: float = 1.0) -> str:
        x = self._validate_x(context_vector)
        best_arm = ""
        best_ucb = -1e18

        for name, arm in self.arms.items():
            if arm.cost_usd > max_budget_usd:
                continue
            theta = np.linalg.solve(arm.A, arm.b)
            A_inv_x = np.linalg.solve(arm.A, x)
            mean_reward = float((theta.T @ x)[0, 0])
            variance = max(0.0, float((x.T @ A_inv_x)[0, 0]))
            uncertainty = float(self.alpha * np.sqrt(variance))
            ucb_score = mean_reward + uncertainty - (self.cost_weight * arm.cost_usd)
            if ucb_score > best_ucb:
                best_ucb = ucb_score
                best_arm = name

        if not best_arm:
            raise RuntimeError("No arm satisfies the per-query budget constraint")
        return best_arm

    def update(self, arm_name: str, context_vector: np.ndarray, observed_reward: float) -> None:
        if arm_name not in self.arms:
            raise KeyError(f"Unknown arm '{arm_name}'")
        arm = self.arms[arm_name]
        x = self._validate_x(context_vector)
        arm.A += x @ x.T
        arm.b += float(observed_reward) * x

    def save(self, path: Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "d": self.d,
            "alpha": self.alpha,
            "cost_weight": self.cost_weight,
            "arms": {k: v.to_dict() for k, v in self.arms.items()},
        }
        p.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "LinUCBContextualBandit":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        bandit = cls(
            dimension=int(data["d"]),
            alpha=float(data["alpha"]),
            cost_weight=float(data["cost_weight"]),
        )
        bandit.arms = {k: LinUCBArm.from_dict(v) for k, v in data["arms"].items()}
        return bandit
