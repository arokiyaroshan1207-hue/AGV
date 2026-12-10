"""Autonomous A* grid path planning and LiDAR obstacle avoidance for AGV-200."""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from onboard.kinematics import Pose2D


@dataclass(frozen=True)
class ObstacleCircle:
    x: float
    y: float
    radius: float


class WarehouseNavigator:
    """2D occupancy grid A* planner + simulated 360-deg LiDAR & reactive avoidance."""

    def __init__(
        self,
        bounds: Tuple[float, float, float, float] = (-6.0, 12.0, -5.0, 5.0),
        resolution_m: float = 0.4,
        robot_clearance_m: float = 0.65,
        obstacles: Sequence[ObstacleCircle] = (),
    ) -> None:
        self.x_min, self.x_max, self.y_min, self.y_max = bounds
        self.res = resolution_m
        self.clearance = robot_clearance_m
        self.obstacles: List[ObstacleCircle] = list(obstacles)
        self.cols = int(round((self.x_max - self.x_min) / self.res)) + 1
        self.rows = int(round((self.y_max - self.y_min) / self.res)) + 1

    def _to_grid(self, x: float, y: float) -> Tuple[int, int]:
        gx = max(0, min(self.cols - 1, int(round((x - self.x_min) / self.res))))
        gy = max(0, min(self.rows - 1, int(round((y - self.y_min) / self.res))))
        return gx, gy

    def _to_world(self, gx: int, gy: int) -> Tuple[float, float]:
        return self.x_min + gx * self.res, self.y_min + gy * self.res

    def is_blocked(self, x: float, y: float) -> bool:
        if not (self.x_min <= x <= self.x_max and self.y_min <= y <= self.y_max):
            return True
        for obs in self.obstacles:
            if math.hypot(x - obs.x, y - obs.y) <= (obs.radius + self.clearance):
                return True
        return False

    def plan_astar(self, start: Tuple[float, float], goal: Tuple[float, float]) -> List[Tuple[float, float]]:
        sg = self._to_grid(*start)
        gg = self._to_grid(*goal)

        open_heap: List[Tuple[float, Tuple[int, int]]] = [(0.0, sg)]
        came_from: dict[Tuple[int, int], Tuple[int, int]] = {}
        g_score: dict[Tuple[int, int], float] = {sg: 0.0}
        neighbors = [
            (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
            (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414),
        ]

        while open_heap:
            _, cur = heapq.heappop(open_heap)
            if cur == gg:
                path: List[Tuple[float, float]] = []
                while cur in came_from:
                    path.append(self._to_world(*cur))
                    cur = came_from[cur]
                path.append(start)
                path.reverse()
                path[-1] = goal
                return path

            for dx, dy, step_cost in neighbors:
                nx, ny = cur[0] + dx, cur[1] + dy
                if not (0 <= nx < self.cols and 0 <= ny < self.rows):
                    continue
                wx, wy = self._to_world(nx, ny)
                if (nx, ny) != gg and self.is_blocked(wx, wy):
                    continue
                tentative = g_score[cur] + step_cost
                if tentative < g_score.get((nx, ny), float("inf")):
                    came_from[(nx, ny)] = cur
                    g_score[(nx, ny)] = tentative
                    h = math.hypot(gg[0] - nx, gg[1] - ny)
                    heapq.heappush(open_heap, (tentative + h, (nx, ny)))

        raise ValueError(f"No collision-free path found from {start} to {goal}")

    def simulate_lidar_scan(self, pose: Pose2D, num_beams: int = 36, max_range_m: float = 8.0) -> List[float]:
        """Ray-cast 360-deg LiDAR distances against circular obstacles and room bounds."""
        ranges: List[float] = []
        for i in range(num_beams):
            ang = pose.theta + (2.0 * math.pi * i / num_beams)
            dx, dy = math.cos(ang), math.sin(ang)
            best = max_range_m
            for obs in self.obstacles:
                ocx, ocy = obs.x - pose.x, obs.y - pose.y
                proj = ocx * dx + ocy * dy
                if proj <= 0.0:
                    continue
                d_perp_sq = (ocx * ocx + ocy * ocy) - proj * proj
                r_sq = obs.radius * obs.radius
                if d_perp_sq <= r_sq:
                    hit_dist = proj - math.sqrt(r_sq - d_perp_sq)
                    if 0.05 < hit_dist < best:
                        best = hit_dist
            ranges.append(round(best, 3))
        return ranges

    def compute_pursuit_twist(
        self,
        pose: Pose2D,
        waypoint: Tuple[float, float],
        min_front_lidar_m: float,
        cruise_speed_mps: float = 1.35,
    ) -> Tuple[float, float]:
        """Pure-pursuit steering with LiDAR safety slowdown/hold zones."""
        dx = waypoint[0] - pose.x
        dy = waypoint[1] - pose.y
        dist = math.hypot(dx, dy)
        desired_yaw = math.atan2(dy, dx)
        yaw_err = math.atan2(math.sin(desired_yaw - pose.theta), math.cos(desired_yaw - pose.theta))

        w = max(-1.1, min(1.1, 2.2 * yaw_err))
        if min_front_lidar_m < 0.75:
            return 0.0, w * 0.5  # Emergency hold zone
        speed_scale = 1.0 if min_front_lidar_m > 1.8 else (min_front_lidar_m - 0.75) / 1.05
        turn_scale = max(0.35, 1.0 - abs(yaw_err) / math.pi)
        approach_scale = min(1.0, dist / 0.8)
        v = cruise_speed_mps * speed_scale * turn_scale * approach_scale
        return round(v, 3), round(w, 3)
