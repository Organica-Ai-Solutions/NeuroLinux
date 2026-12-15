#!/usr/bin/env python3
"""
Simulation Agent — Physics-based hardware simulator for NeuroLinux

Replaces real hardware in testing environments using PyBullet.
Falls back to a lightweight kinematic model when PyBullet is unavailable.
"""

import asyncio
import json
import logging
import math
import os
import sys
import time
from typing import Dict, Any, Optional, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base_agent import BaseAgent, run_agent

# Try PyBullet for physics simulation
try:
    import pybullet as p
    import pybullet_data
    PYBULLET_AVAILABLE = True
except ImportError:
    PYBULLET_AVAILABLE = False

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | SimAgent | %(message)s')


class KinematicModel:
    """Lightweight kinematic model used when PyBullet is unavailable."""

    def __init__(self):
        self.position = [0.0, 0.0, 0.0]   # x, y, z metres
        self.velocity = [0.0, 0.0, 0.0]
        self.orientation = [0.0, 0.0, 0.0]  # roll, pitch, yaw radians
        self.motor_speeds: Dict[int, float] = {}
        self.gpio_states: Dict[int, int] = {}

    def step(self, dt: float = 0.01):
        """Advance simulation by dt seconds."""
        # Simple Euler integration
        for i in range(3):
            self.position[i] += self.velocity[i] * dt
        # Apply simple drag
        self.velocity = [v * 0.95 for v in self.velocity]

    def set_motor(self, motor_id: int, velocity: float):
        self.motor_speeds[motor_id] = velocity
        # Map motor velocity to body velocity (simplified)
        if motor_id == 0:
            self.velocity[0] = velocity
        elif motor_id == 1:
            self.velocity[1] = velocity
        elif motor_id == 2:
            self.velocity[2] = velocity

    def set_gpio(self, pin: int, value: int):
        self.gpio_states[pin] = value

    def get_state(self) -> Dict:
        return {
            "position": self.position.copy(),
            "velocity": self.velocity.copy(),
            "orientation": self.orientation.copy(),
            "motor_speeds": dict(self.motor_speeds),
            "gpio_states": dict(self.gpio_states),
        }


class BulletSim:
    """PyBullet-based physics simulation."""

    def __init__(self):
        self.physics_client = p.connect(p.DIRECT)  # headless
        p.setAdditionalSearchPath(pybullet_data.getDataPath())
        p.setGravity(0, 0, -9.81)
        p.loadURDF("plane.urdf")

        # Load a simple box as the robot body
        self.robot = p.loadURDF(
            "r2d2.urdf",
            basePosition=[0, 0, 0.5],
            useFixedBase=False
        )
        self.motor_speeds: Dict[int, float] = {}
        self.gpio_states: Dict[int, int] = {}

    def step(self, steps: int = 1):
        for _ in range(steps):
            p.stepSimulation()

    def set_motor(self, motor_id: int, velocity: float):
        self.motor_speeds[motor_id] = velocity
        num_joints = p.getNumJoints(self.robot)
        joint_idx = motor_id % max(num_joints, 1)
        if num_joints > 0:
            p.setJointMotorControl2(
                self.robot,
                joint_idx,
                p.VELOCITY_CONTROL,
                targetVelocity=velocity * 10,
                force=500
            )

    def set_gpio(self, pin: int, value: int):
        self.gpio_states[pin] = value

    def get_state(self) -> Dict:
        pos, orn = p.getBasePositionAndOrientation(self.robot)
        vel, ang = p.getBaseVelocity(self.robot)
        euler = p.getEulerFromQuaternion(orn)
        return {
            "position": list(pos),
            "velocity": list(vel),
            "orientation": list(euler),
            "motor_speeds": dict(self.motor_speeds),
            "gpio_states": dict(self.gpio_states),
            "engine": "pybullet",
        }

    def shutdown(self):
        p.disconnect(self.physics_client)


class SimAgent(BaseAgent):
    """
    Physics simulation agent for NeuroLinux.

    Intercepts hardware action events and simulates their physical effects,
    publishing sensor readings back to the agent network.
    """

    SIM_TICK_HZ = 50  # simulation steps per second

    def __init__(self):
        super().__init__("simulation", "sim")
        self.sim = None
        self.sim_time = 0.0
        self.tick_interval = 1.0 / self.SIM_TICK_HZ

        self.subscribed_topics.extend([
            "action.execute",
            "action.queue",
            "sim.reset",
            "sim.get_state",
            "hw.motor_command",
            "hw.gpio_set",
        ])

    async def on_start(self):
        if PYBULLET_AVAILABLE:
            try:
                self.sim = BulletSim()
                self.logger.info("PyBullet simulation engine initialized")
            except Exception as e:
                self.logger.warning(f"PyBullet failed ({e}), using kinematic model")
                self.sim = KinematicModel()
        else:
            self.logger.info("PyBullet not installed — using kinematic model")
            self.sim = KinematicModel()

    async def on_stop(self):
        if isinstance(self.sim, BulletSim):
            self.sim.shutdown()
        self.logger.info(f"Simulation ran for {self.sim_time:.1f}s")

    async def run(self):
        self.logger.info("Simulation agent running...")
        last_publish = time.time()
        PUBLISH_INTERVAL = 0.1  # 10 Hz state publishing

        while self.running:
            t0 = time.time()

            # Step physics
            if isinstance(self.sim, BulletSim):
                self.sim.step(steps=1)
            elif isinstance(self.sim, KinematicModel):
                self.sim.step(dt=self.tick_interval)

            self.sim_time += self.tick_interval

            # Publish sensor state at reduced rate
            now = time.time()
            if now - last_publish >= PUBLISH_INTERVAL:
                state = self.sim.get_state()
                state["sim_time"] = self.sim_time
                state["engine"] = "pybullet" if isinstance(self.sim, BulletSim) else "kinematic"
                await self.publish_event("sim.state", state)

                # Publish IMU-like data
                await self.publish_event("sensor.imu", {
                    "position": state["position"],
                    "velocity": state["velocity"],
                    "orientation": state["orientation"],
                    "timestamp": now,
                    "simulated": True,
                })
                last_publish = now

            # Sleep to maintain tick rate
            elapsed = time.time() - t0
            sleep_time = max(0.0, self.tick_interval - elapsed)
            await asyncio.sleep(sleep_time)

    async def on_event(self, topic: str, data: Dict[str, Any]):
        if topic in ("action.execute", "hw.motor_command"):
            action_type = data.get("type", data.get("action_type", ""))
            params = data.get("params", data)

            if action_type == "motor_command":
                motor_id = params.get("motor_id", 0)
                velocity = params.get("velocity", 0.0)
                self.sim.set_motor(motor_id, velocity)
                self.logger.debug(f"[SIM] Motor {motor_id} → {velocity:.3f}")
                await self.publish_event("action.completed", {
                    "type": "motor_command", "simulated": True,
                    "motor_id": motor_id, "velocity": velocity
                })

        elif topic == "hw.gpio_set":
            pin = data.get("pin", 0)
            value = data.get("value", 0)
            self.sim.set_gpio(pin, value)
            await self.publish_event("sensor.gpio", {
                "pin": pin, "value": value, "simulated": True
            })

        elif topic == "sim.reset":
            await self.on_stop()
            await self.on_start()
            self.sim_time = 0.0
            await self.publish_event("sim.reset_complete", {"sim_time": 0.0})

        elif topic == "sim.get_state":
            state = self.sim.get_state()
            state["sim_time"] = self.sim_time
            await self.publish_event("sim.state_response", state)


if __name__ == "__main__":
    run_agent(SimAgent)
