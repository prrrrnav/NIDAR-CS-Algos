import queue
import threading
import time

from gcs_modules.planner_thread import MissionPlanner
from gcs_modules.drone_controller import DroneController
from gcs_modules.battery_monitor import BatteryMonitor
from gcs_modules.detection_listener import HumanDetectionListener

if __name__ == "__main__":
    
    state_lock = threading.Lock()
    shared_state = {
        "mission_phase": "initial_scout",
        "drone1_pos": None, "drone2_pos": None,
        "drone1_status": "initializing", "drone2_status": "initializing"
    }
    
    survivor_queue = queue.Queue()
    drone1_commands = queue.Queue()
    drone2_commands = queue.Queue()

    drone1_conn_str = "udp://:14540"
    drone2_conn_str = "udp://:14541"
    
    threads = []
    
    planner = MissionPlanner(survivor_queue, drone1_commands, drone2_commands, shared_state, state_lock)
    threads.append(planner)
    
    d1_controller = DroneController(1, drone1_commands, shared_state, state_lock, drone1_conn_str, servo_map=[1, 2])
    threads.append(d1_controller)
    
    d2_controller = DroneController(2, drone2_commands, shared_state, state_lock, drone2_conn_str, servo_map=[3, 4])
    threads.append(d2_controller)
    
    battery_monitor = BatteryMonitor([1, 2], {1: drone1_conn_str, 2: drone2_conn_str}, shared_state, state_lock)
    threads.append(battery_monitor)
    
    detection_listener = HumanDetectionListener(survivor_queue)
    threads.append(detection_listener)

    for t in threads:
        t.start()
        
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(1)
    except KeyboardInterrupt:
        print("Ctrl+C detected. Shutting down threads.")
        for t in threads:
            t.running = False

    for t in threads:
        t.join()
        
    print("All threads have finished. Exiting.")