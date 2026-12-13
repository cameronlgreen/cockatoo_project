import sys
import os
import time
import cv2
from ultralytics import YOLO

# Import RTSP_URL (and optional feeder crop coordinates) directly from live_monitor
import live_monitor

species = sys.argv[1].lower() if len(sys.argv) > 1 else "unlabeled"
out_dir = os.path.expanduser(f"~/cockatoo_project/dataset/train/{species}")
os.makedirs(out_dir, exist_ok=True)

# Use high-res stream1 if available, otherwise fall back to stream2
rtsp_url = live_monitor.RTSP_URL
cap = cv2.VideoCapture(rtsp_url)

# Flush a couple of buffered frames to get the live image
for _ in range(3):
    ret, frame = cap.read()
cap.release()

if not ret or frame is None:
    print("ERROR: Failed to grab frame from RTSP stream.")
    sys.exit(1)

ts = time.strftime("%d%b_%H-%M-%S")
full_path = os.path.expanduser(f"~/cockatoo_project/snap_{species}_{ts}.jpg")
cv2.imwrite(full_path, frame)
print(f"Saved full frame: {full_path}")

# Detect bird (COCO class 14) and save tight crop to training folder
detector = YOLO("yolov8n.pt")
results = detector(frame, classes=[14], conf=0.35, verbose=False)

saved = 0
for r in results:
    for i, box in enumerate(r.boxes.xyxy):
        x1, y1, x2, y2 = map(int, box)
        crop = frame[max(0, y1):min(frame.shape[0], y2), max(0, x1):min(frame.shape[1], x2)]
        if crop.size > 0:
            crop_path = os.path.join(out_dir, f"{species}_{ts}_crop{i}.jpg")
            cv2.imwrite(crop_path, crop)
            print(f"Saved training crop: {crop_path} ({crop.shape[1]}x{crop.shape[0]})")
            saved += 1

if saved == 0:
    print(f"No bird auto-detected; inspect {full_path} manually.")
