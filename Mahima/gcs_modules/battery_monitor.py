import threading
import asyncio
from mavsdk import System

class BatteryMonitor(threading.Thread):
    def __init__(self, drone_ids, connection_strings, shared_state, state_lock, critical_threshold=0.25):
        super().__init__()
        self.drone_ids = drone_ids
        self.connection_strings = connection_strings
        self.state = shared_state
        self.lock = state_lock
        self.critical_threshold = critical_threshold
        self.drones = {id: System() for id in drone_ids}
        self.rtl_triggered = {id: False for id in drone_ids}

    def run(self):
        try:
            asyncio.run(self.main_loop())
        except Exception as e:
            print(f"Battery Monitor: Critical error in event loop: {e}")

    async def main_loop(self):
        connect_tasks = [self.drones[id].connect(system_address=self.connection_strings[id]) for id in self.drone_ids]
        await asyncio.gather(*connect_tasks)
        print("Battery Monitor: Connected to all drones.")

        monitor_tasks = [self.monitor_drone_battery(id) for id in self.drone_ids]
        await asyncio.gather(*monitor_tasks)

    async def monitor_drone_battery(self, drone_id):
        drone = self.drones[drone_id]
        
        async for battery_status in drone.telemetry.battery():
            remaining = battery_status.remaining_percent
            
            if remaining < self.critical_threshold and not self.rtl_triggered[drone_id]:
                print(f"CRITICAL: Drone {drone_id} battery low ({remaining:.2f}%). Triggering RTL.")
                self.rtl_triggered[drone_id] = True
                
                with self.lock:
                    self.state[f"drone{drone_id}_status"] = "rtl_low_battery"
                
                try:
                    await drone.action.return_to_launch()
                except Exception as e:
                    print(f"Drone {drone_id}: Failed to send RTL command. Error: {e}")
            
            elif remaining >= self.critical_threshold and self.rtl_triggered[drone_id]:
                self.rtl_triggered[drone_id] = False
                
            await asyncio.sleep(5)