# src/vision_engine.py
import cv2
import mediapipe as mp
from ultralytics import YOLO
from src.config import CLASS_MAP, TRACKER_CONFIG, CONF_THRESHOLD, TARGET_CLASSES, MP_CONFIDENCE

class VisionEngine:
    def __init__(self, model_path):
        # 1. Init YOLO
        print(f"[INFO] Loading YOLO: {model_path}...")
        self.model = YOLO(model_path)
        
        # 2. Init MediaPipe Hands
        print(f"[INFO] Loading MediaPipe Hands...")
        self.mp_hands = mp.solutions.hands
        self.hands_detector = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=MP_CONFIDENCE,
            min_tracking_confidence=MP_CONFIDENCE
        )
    
    def process_stream(self, video_path):
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return

        while True:
            ret, frame = cap.read()
            if not ret: break

            # A. XỬ LÝ YOLO (VẬT THỂ)
            results = self.model.track(
                source=frame,
                tracker=TRACKER_CONFIG,
                persist=True,
                conf=CONF_THRESHOLD,
                classes=TARGET_CLASSES, 
                verbose=False
            )
            
            detected_objects = []
            if results[0].boxes.id is not None:
                boxes = results[0].boxes.xyxy.cpu().numpy()
                track_ids = results[0].boxes.id.int().cpu().numpy()
                class_ids = results[0].boxes.cls.int().cpu().numpy()

                for box, track_id, class_id in zip(boxes, track_ids, class_ids):
                    label = CLASS_MAP.get(class_id, "unknown")
                    x1, y1, x2, y2 = map(int, box)
                    detected_objects.append({
                        "id": track_id,
                        "label": label,
                        "bbox": (x1, y1, x2, y2),
                        "center": (int((x1+x2)/2), int((y1+y2)/2))
                    })

            # B. XỬ LÝ MEDIAPIPE (BÀN TAY & KHỚP)
            # MediaPipe cần ảnh RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_results = self.hands_detector.process(frame_rgb)
            
            detected_hands = []
            if mp_results.multi_hand_landmarks:
                for idx, hand_landmarks in enumerate(mp_results.multi_hand_landmarks):
                    # Lấy nhãn trái/phải
                    hand_label = mp_results.multi_handedness[idx].classification[0].label
                    # Convert landmarks sang pixel
                    h, w, c = frame.shape
                    landmarks_pixel = []
                    x_list = []
                    y_list = []
                    
                    for lm in hand_landmarks.landmark:
                        cx, cy = int(lm.x * w), int(lm.y * h)
                        landmarks_pixel.append((cx, cy))
                        x_list.append(cx)
                        y_list.append(cy)
                    
                    # Tạo bbox bao quanh tay (để vẽ nếu cần)
                    x_min, x_max = min(x_list), max(x_list)
                    y_min, y_max = min(y_list), max(y_list)
                    
                    detected_hands.append({
                        "id": f"hand_{idx}", # ID tạm
                        "type": f"HAND_{hand_label.upper()}", # HAND_LEFT / HAND_RIGHT
                        "landmarks": landmarks_pixel, # List 21 điểm (x,y)
                        "bbox": (x_min, y_min, x_max, y_max),
                        "wrist": landmarks_pixel[0],      # Cổ tay
                        "index_tip": landmarks_pixel[8],  # Đầu ngón trỏ
                        "thumb_tip": landmarks_pixel[4]   # Đầu ngón cái
                    })

            yield frame, detected_objects, detected_hands

        cap.release()