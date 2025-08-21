import threading
import time
import os
from fastkml import kml

class HumanDetectionListener(threading.Thread):
    def __init__(self, survivor_queue, detection_folder='incoming_detections'):
        super().__init__()
        self.survivor_queue = survivor_queue
        self.detection_folder = detection_folder
        self.running = True

    def run(self):
        print("Detection Listener Thread Started.")
        if not os.path.exists(self.detection_folder):
            os.makedirs(self.detection_folder)
            
        while self.running:
            for filename in os.listdir(self.detection_folder):
                if filename.endswith(".kml"):
                    filepath = os.path.join(self.detection_folder, filename)
                    try:
                        with open(filepath, 'rb') as f:
                            k = kml.KML()
                            k.from_string(f.read())
                            features = list(k.features())
                            if features:
                                placemark = list(features[0].features())[0] if hasattr(features[0], 'features') else features[0]
                                point = placemark.geometry
                                coordinates = (point.y, point.x) # (lat, lon)
                                self.survivor_queue.put(coordinates)
                                print(f"Listener: Detected new survivor at {coordinates}")
                        
                        os.remove(filepath)

                    except Exception as e:
                        print(f"Listener: Error processing file {filename}. Error: {e}")
                        os.remove(filepath)
            
            time.sleep(2)