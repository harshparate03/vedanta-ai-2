"""Offline model check. Run each backend in its own dependency environment."""
import argparse
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
parser = argparse.ArgumentParser()
parser.add_argument('backend', choices=['onnx', 'pytorch'])
parser.add_argument('--output', required=True)
args = parser.parse_args()
import cv2
if args.backend == 'onnx':
    from vedanta.onnx_detector import ONNXDetector
    model = ONNXDetector(root / 'models/plant_disease_best.onnx')
else:
    from ultralytics import YOLO
    model = YOLO(root / 'models/plant_disease_best.pt')
rows = []
for path in sorted((root / 'static/home_page_img_examples').iterdir()):
    image = cv2.imread(str(path))
    if image is None:
        continue
    result = model.predict(image, conf=0.25, iou=0.4, verbose=False)[0]
    boxes = sorted([dict(label=int(box.cls[0]), confidence=float(box.conf[0]),
                         xyxy=box.xyxy[0].tolist()) for box in result.boxes],
                   key=lambda box: (box['label'], -box['confidence']))
    rows.append(dict(image=path.name, detections=boxes))
Path(args.output).write_text(json.dumps(rows, indent=2), encoding='utf-8')
print(args.backend, 'samples=', len(rows), 'other_backend_imported=',
      ('torch' in sys.modules if args.backend == 'onnx' else 'onnxruntime' in sys.modules))
