#!/usr/bin/env python3
"""
NeuroLinux SLAM & Navigation
Simultaneous Localization and Mapping with autonomous navigation
"""

import math
import time
import threading
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass, field
from collections import deque
import json

@dataclass
class Point:
    x: float
    y: float
    
    def distance_to(self, other: 'Point') -> float:
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)
    
    def to_dict(self) -> Dict:
        return {"x": self.x, "y": self.y}

@dataclass
class Pose:
    x: float
    y: float
    theta: float  # Heading in radians
    
    def to_dict(self) -> Dict:
        return {"x": self.x, "y": self.y, "theta": self.theta, "heading_deg": math.degrees(self.theta)}

@dataclass
class Obstacle:
    x: float
    y: float
    radius: float = 0.2
    confidence: float = 1.0
    
    def to_dict(self) -> Dict:
        return {"x": self.x, "y": self.y, "radius": self.radius, "confidence": self.confidence}

@dataclass
class MapCell:
    x: int
    y: int
    occupied: float = 0.5  # 0=free, 1=occupied, 0.5=unknown
    visited: bool = False

class OccupancyGrid:
    """2D occupancy grid map"""
    
    def __init__(self, width: float = 10.0, height: float = 10.0, resolution: float = 0.1):
        self.width = width
        self.height = height
        self.resolution = resolution
        self.cols = int(width / resolution)
        self.rows = int(height / resolution)
        self.origin_x = -width / 2
        self.origin_y = -height / 2
        self.grid = [[0.5 for _ in range(self.cols)] for _ in range(self.rows)]
    
    def world_to_grid(self, x: float, y: float) -> Tuple[int, int]:
        """Convert world coordinates to grid indices"""
        col = int((x - self.origin_x) / self.resolution)
        row = int((y - self.origin_y) / self.resolution)
        return max(0, min(col, self.cols-1)), max(0, min(row, self.rows-1))
    
    def grid_to_world(self, col: int, row: int) -> Tuple[float, float]:
        """Convert grid indices to world coordinates"""
        x = self.origin_x + col * self.resolution + self.resolution / 2
        y = self.origin_y + row * self.resolution + self.resolution / 2
        return x, y
    
    def update_cell(self, x: float, y: float, occupied: bool):
        """Update cell occupancy using log-odds"""
        col, row = self.world_to_grid(x, y)
        if 0 <= col < self.cols and 0 <= row < self.rows:
            # Log-odds update
            current = self.grid[row][col]
            if occupied:
                self.grid[row][col] = min(0.95, current + 0.1)
            else:
                self.grid[row][col] = max(0.05, current - 0.05)
    
    def is_occupied(self, x: float, y: float, threshold: float = 0.7) -> bool:
        """Check if position is occupied"""
        col, row = self.world_to_grid(x, y)
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return self.grid[row][col] > threshold
        return True  # Out of bounds = occupied
    
    def get_cell(self, x: float, y: float) -> float:
        """Get cell occupancy value"""
        col, row = self.world_to_grid(x, y)
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return self.grid[row][col]
        return 1.0
    
    def to_dict(self) -> Dict:
        return {
            "width": self.width,
            "height": self.height,
            "resolution": self.resolution,
            "cols": self.cols,
            "rows": self.rows,
            "grid": self.grid
        }


class Odometry:
    """Dead reckoning odometry"""
    
    def __init__(self, wheel_base: float = 0.2, wheel_radius: float = 0.05):
        self.wheel_base = wheel_base
        self.wheel_radius = wheel_radius
        self.pose = Pose(0, 0, 0)
        self._last_time = time.time()
    
    def update(self, left_speed: float, right_speed: float):
        """Update pose from wheel speeds"""
        dt = time.time() - self._last_time
        self._last_time = time.time()
        
        # Convert to linear velocities (assuming speed is in motor units)
        v_left = left_speed / 255.0 * 0.5  # Max 0.5 m/s
        v_right = right_speed / 255.0 * 0.5
        
        # Differential drive kinematics
        v = (v_left + v_right) / 2
        omega = (v_right - v_left) / self.wheel_base
        
        # Update pose
        if abs(omega) < 0.001:
            # Straight line
            self.pose.x += v * dt * math.cos(self.pose.theta)
            self.pose.y += v * dt * math.sin(self.pose.theta)
        else:
            # Arc
            r = v / omega
            self.pose.x += r * (math.sin(self.pose.theta + omega * dt) - math.sin(self.pose.theta))
            self.pose.y += r * (math.cos(self.pose.theta) - math.cos(self.pose.theta + omega * dt))
            self.pose.theta += omega * dt
        
        # Normalize theta
        self.pose.theta = math.atan2(math.sin(self.pose.theta), math.cos(self.pose.theta))
    
    def reset(self, x: float = 0, y: float = 0, theta: float = 0):
        """Reset odometry"""
        self.pose = Pose(x, y, theta)


class PathPlanner:
    """A* path planning"""
    
    def __init__(self, occupancy_grid: OccupancyGrid):
        self.grid = occupancy_grid
    
    def plan(self, start: Point, goal: Point) -> List[Point]:
        """Plan path from start to goal using A*"""
        start_cell = self.grid.world_to_grid(start.x, start.y)
        goal_cell = self.grid.world_to_grid(goal.x, goal.y)
        
        # A* algorithm
        open_set = {start_cell}
        came_from = {}
        g_score = {start_cell: 0}
        f_score = {start_cell: self._heuristic(start_cell, goal_cell)}
        
        while open_set:
            current = min(open_set, key=lambda x: f_score.get(x, float('inf')))
            
            if current == goal_cell:
                return self._reconstruct_path(came_from, current)
            
            open_set.remove(current)
            
            for neighbor in self._get_neighbors(current):
                if self.grid.grid[neighbor[1]][neighbor[0]] > 0.7:
                    continue  # Occupied
                
                tentative_g = g_score[current] + 1
                
                if tentative_g < g_score.get(neighbor, float('inf')):
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f_score[neighbor] = tentative_g + self._heuristic(neighbor, goal_cell)
                    open_set.add(neighbor)
        
        return []  # No path found
    
    def _heuristic(self, a: Tuple[int, int], b: Tuple[int, int]) -> float:
        """Manhattan distance heuristic"""
        return abs(a[0] - b[0]) + abs(a[1] - b[1])
    
    def _get_neighbors(self, cell: Tuple[int, int]) -> List[Tuple[int, int]]:
        """Get valid neighboring cells"""
        neighbors = []
        for dx, dy in [(0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1)]:
            nx, ny = cell[0] + dx, cell[1] + dy
            if 0 <= nx < self.grid.cols and 0 <= ny < self.grid.rows:
                neighbors.append((nx, ny))
        return neighbors
    
    def _reconstruct_path(self, came_from: Dict, current: Tuple[int, int]) -> List[Point]:
        """Reconstruct path from A* result"""
        path = []
        while current in came_from:
            x, y = self.grid.grid_to_world(current[0], current[1])
            path.append(Point(x, y))
            current = came_from[current]
        path.reverse()
        return path


class NavigationController:
    """Pure pursuit path following controller"""
    
    def __init__(self, lookahead: float = 0.3, max_speed: int = 150):
        self.lookahead = lookahead
        self.max_speed = max_speed
        self.path: List[Point] = []
        self.current_index = 0
    
    def set_path(self, path: List[Point]):
        """Set path to follow"""
        self.path = path
        self.current_index = 0
    
    def compute_control(self, pose: Pose) -> Tuple[int, int]:
        """Compute motor commands to follow path"""
        if not self.path or self.current_index >= len(self.path):
            return 0, 0
        
        # Find lookahead point
        lookahead_point = self._find_lookahead(pose)
        if not lookahead_point:
            return 0, 0
        
        # Compute steering
        dx = lookahead_point.x - pose.x
        dy = lookahead_point.y - pose.y
        
        # Transform to robot frame
        local_x = dx * math.cos(pose.theta) + dy * math.sin(pose.theta)
        local_y = -dx * math.sin(pose.theta) + dy * math.cos(pose.theta)
        
        # Pure pursuit curvature
        if abs(local_x) < 0.01:
            curvature = 0
        else:
            curvature = 2 * local_y / (local_x**2 + local_y**2)
        
        # Convert to differential drive
        wheel_base = 0.2
        v = self.max_speed
        omega = curvature * v
        
        left = int(v - omega * wheel_base / 2)
        right = int(v + omega * wheel_base / 2)
        
        # Clamp
        left = max(-255, min(255, left))
        right = max(-255, min(255, right))
        
        return left, right
    
    def _find_lookahead(self, pose: Pose) -> Optional[Point]:
        """Find lookahead point on path"""
        robot_pos = Point(pose.x, pose.y)
        
        # Update current index
        while self.current_index < len(self.path) - 1:
            if robot_pos.distance_to(self.path[self.current_index]) < self.lookahead:
                self.current_index += 1
            else:
                break
        
        if self.current_index < len(self.path):
            return self.path[self.current_index]
        return None
    
    def is_complete(self, pose: Pose, tolerance: float = 0.1) -> bool:
        """Check if path following is complete"""
        if not self.path:
            return True
        goal = self.path[-1]
        return Point(pose.x, pose.y).distance_to(goal) < tolerance


class SLAMNavigator:
    """Complete SLAM and navigation system"""
    
    def __init__(self):
        self.map = OccupancyGrid(width=10.0, height=10.0, resolution=0.1)
        self.odometry = Odometry()
        self.planner = PathPlanner(self.map)
        self.controller = NavigationController()
        self.obstacles: List[Obstacle] = []
        self._running = False
        self._motor_callback = None
        self._nav_thread = None
    
    def set_motor_callback(self, callback):
        """Set callback for motor commands"""
        self._motor_callback = callback
    
    def update_sensors(self, imu: Dict, distance: Dict):
        """Update from sensor readings"""
        # Update map from distance sensor
        if "front" in distance:
            dist = distance["front"] / 100.0  # cm to m
            if dist < 4.0:  # Max range
                # Calculate obstacle position
                obs_x = self.odometry.pose.x + dist * math.cos(self.odometry.pose.theta)
                obs_y = self.odometry.pose.y + dist * math.sin(self.odometry.pose.theta)
                self.map.update_cell(obs_x, obs_y, True)
                
                # Mark free space along ray
                steps = int(dist / self.map.resolution)
                for i in range(steps):
                    t = i / steps
                    fx = self.odometry.pose.x + t * dist * math.cos(self.odometry.pose.theta)
                    fy = self.odometry.pose.y + t * dist * math.sin(self.odometry.pose.theta)
                    self.map.update_cell(fx, fy, False)
    
    def update_odometry(self, left_speed: int, right_speed: int):
        """Update odometry from motor speeds"""
        self.odometry.update(left_speed, right_speed)
    
    def navigate_to(self, x: float, y: float) -> bool:
        """Navigate to target position"""
        goal = Point(x, y)
        start = Point(self.odometry.pose.x, self.odometry.pose.y)
        
        # Plan path
        path = self.planner.plan(start, goal)
        if not path:
            print(f"⚠️ No path found to ({x}, {y})")
            return False
        
        print(f"🗺️ Path planned with {len(path)} waypoints")
        self.controller.set_path(path)
        
        # Start navigation
        self._running = True
        self._nav_thread = threading.Thread(target=self._navigation_loop, daemon=True)
        self._nav_thread.start()
        return True
    
    def _navigation_loop(self):
        """Navigation control loop"""
        while self._running:
            if self.controller.is_complete(self.odometry.pose):
                print("✅ Navigation complete")
                self._running = False
                if self._motor_callback:
                    self._motor_callback(0, 0)
                break
            
            # Compute control
            left, right = self.controller.compute_control(self.odometry.pose)
            
            # Send to motors
            if self._motor_callback:
                self._motor_callback(left, right)
            
            # Update odometry
            self.odometry.update(left, right)
            
            time.sleep(0.05)  # 20Hz control loop
    
    def stop(self):
        """Stop navigation"""
        self._running = False
        if self._motor_callback:
            self._motor_callback(0, 0)
    
    def get_pose(self) -> Dict:
        """Get current pose"""
        return self.odometry.pose.to_dict()
    
    def get_map(self) -> Dict:
        """Get current map"""
        return self.map.to_dict()
    
    def get_status(self) -> Dict:
        """Get navigation status"""
        return {
            "pose": self.odometry.pose.to_dict(),
            "navigating": self._running,
            "path_length": len(self.controller.path),
            "current_waypoint": self.controller.current_index,
            "map_size": f"{self.map.cols}x{self.map.rows}"
        }
    
    def explore(self):
        """Autonomous exploration"""
        # Find nearest unexplored area
        pose = self.odometry.pose
        best_target = None
        best_dist = float('inf')
        
        for row in range(self.map.rows):
            for col in range(self.map.cols):
                if 0.4 < self.map.grid[row][col] < 0.6:  # Unknown
                    x, y = self.map.grid_to_world(col, row)
                    dist = math.sqrt((x - pose.x)**2 + (y - pose.y)**2)
                    if dist < best_dist and dist > 0.5:  # Not too close
                        best_dist = dist
                        best_target = (x, y)
        
        if best_target:
            print(f"🔍 Exploring to ({best_target[0]:.2f}, {best_target[1]:.2f})")
            self.navigate_to(best_target[0], best_target[1])
        else:
            print("✅ Exploration complete - map fully explored")


# Singleton
_navigator = None

def get_navigator() -> SLAMNavigator:
    global _navigator
    if _navigator is None:
        _navigator = SLAMNavigator()
    return _navigator
