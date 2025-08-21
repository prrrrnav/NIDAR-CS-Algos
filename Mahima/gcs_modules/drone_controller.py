import threading
import asyncio
import queue
from mavsdk import System

class DroneController(threading.Thread):
    def __init__(self, drone_id, command_queue, shared_state, state_lock, connection_string, servo_map):
        super().__init__()
        self.drone_id = drone_id
        self.commands = command_queue
        self.state = shared_state
        self.lock = state_lock
        self.connection_string = connection_string
        self.drone = System()
        self.servo1_num, self.servo2_num = servo_map
        self.SERVO_RELEASE_POS = 1.0
        self.SERVO_LOCK_POS = -1.0
        self.packages_remaining = 2

    def run(self):
        try:
            asyncio.run(self.main_loop())
        except Exception as e:
            print(f"Drone {self.drone_id}: Critical error in event loop: {e}")

    async def main_loop(self):
        await self.drone.connect(system_address=self.connection_string)
        print(f"Drone {self.drone_id}: Connected.")
        
        asyncio.create_task(self.update_telemetry())
        
        while True:
            try:
                task = self.commands.get_nowait()
                if task["command"] == "start_scout":
                    await self.execute_scout(task["waypoints"])
                elif task["command"] in ["deliver_payloads", "deliver_payloads_optimized"]:
                    await self.execute_delivery(task["targets"])
            except queue.Empty:
                await asyncio.sleep(0.5)

    async def update_telemetry(self):
        async for position in self.drone.telemetry.position():
            with self.lock:
                self.state[f"drone{self.drone_id}_pos"] = (position.latitude_deg, position.longitude_deg)
        
        async for in_air in self.drone.telemetry.in_air():
            with self.lock:
                if not in_air and self.state.get(f"drone{self.drone_id}_status") == "returning_for_rearm":
                    self.state[f"drone{self.drone_id}_status"] = "at_gcs"
                    print(f"Drone {self.drone_id}: Landed at GCS.")

    async def execute_scout(self, waypoints):
        with self.lock: self.state[f"drone{self.drone_id}_status"] = "scouting"
        print(f"Drone {self.drone_id}: Starting scout mission.")
        await asyncio.sleep(10) # Placeholder for mission duration
        print(f"Drone {self.drone_id}: Scout mission complete.")
        with self.lock: self.state[f"drone{self.drone_id}_status"] = "scout_complete"

    async def execute_delivery(self, targets):
        with self.lock: self.state[f"drone{self.drone_id}_status"] = "delivering"
        print(f"Drone {self.drone_id}: Starting delivery to {len(targets)} targets.")
        
        self.packages_remaining = 2
        
        for target_coord in targets:
            if self.packages_remaining == 0:
                print(f"Drone {self.drone_id}: Out of packages.")
                break
            print(f"Drone {self.drone_id}: Flying to target {target_coord}.")
            await self.drone.action.goto_location(target_coord[0], target_coord[1], 20, 0)
            await self.drop_package()

        print(f"Drone {self.drone_id}: Deliveries complete. Returning to launch.")
        await self.drone.action.return_to_launch()
        with self.lock: self.state[f"drone{self.drone_id}_status"] = "returning_for_rearm"
    
    async def drop_package(self):
        servo_to_use = self.servo1_num if self.packages_remaining == 2 else self.servo2_num
        print(f"Drone {self.drone_id}: Dropping package from bay {3 - self.packages_remaining} (Servo {servo_to_use}).")
        
        try:
            await self.drone.action.set_actuator(servo_to_use, self.SERVO_RELEASE_POS)
            await asyncio.sleep(2)
            await self.drone.action.set_actuator(servo_to_use, self.SERVO_LOCK_POS)
            self.packages_remaining -= 1
            print(f"Drone {self.drone_id}: Drop successful. {self.packages_remaining} packages left.")
        except Exception as e:
            print(f"Drone {self.drone_id}: Failed to control servo {servo_to_use}. Error: {e}")