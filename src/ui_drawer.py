# src/ui_drawer.py
import cv2
import numpy as np

class UIDrawer:
    def __init__(self):
        # Màu sắc (BGR)
        self.COLOR_BG = (30, 30, 30)
        self.COLOR_ACTIVE = (0, 255, 255)  # Vàng
        self.COLOR_DONE = (0, 255, 0)      # Xanh lá
        self.COLOR_WAIT = (100, 100, 100)  # Xám
        self.COLOR_FATAL = (0, 0, 200) # Đỏ đậ

    def draw_transparent_rect(self, img, x, y, w, h, color, alpha=0.6):
        """Vẽ hình chữ nhật trong suốt làm nền"""
        overlay = img.copy()
        cv2.rectangle(overlay, (x, y), (x+w, y+h), color, -1)
        cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)

    def draw_corner_rect(self, img, bbox, color, thickness=2, length=20):
        """Vẽ 4 góc thay vì vẽ cả hình chữ nhật"""
        x1, y1, x2, y2 = bbox
        # Top-Left
        cv2.line(img, (x1, y1), (x1 + length, y1), color, thickness)
        cv2.line(img, (x1, y1), (x1, y1 + length), color, thickness)
        # Top-Right
        cv2.line(img, (x2, y1), (x2 - length, y1), color, thickness)
        cv2.line(img, (x2, y1), (x2, y1 + length), color, thickness)
        # Bottom-Left
        cv2.line(img, (x1, y2), (x1 + length, y2), color, thickness)
        cv2.line(img, (x1, y2), (x1, y2 - length), color, thickness)
        # Bottom-Right
        cv2.line(img, (x2, y2), (x2 - length, y2), color, thickness)
        cv2.line(img, (x2, y2), (x2, y2 - length), color, thickness)

    def draw_sidebar(self, img, steps, current_step_idx, sop_status):
        if sop_status.get('signal') == "SHOW_FATAL_ERROR":
            return # Không vẽ sidebar nếu đang hiện lỗi to
        h, w, _ = img.shape
        panel_w = 250
        
        error_type = sop_status.get('error')
        bg_color = (0, 0, 0)
        title_color = self.COLOR_ACTIVE
        
        # [UPDATE] Thêm case cho TIMEOUT
        if error_type == "WRONG_OBJECT":
            bg_color = (0, 0, 150) # Đỏ
            title_color = (0, 0, 255)
        elif error_type == "TOO_SHORT":
            bg_color = (0, 100, 150) # Cam
            title_color = (0, 165, 255)
        elif error_type == "TIMEOUT":
            bg_color = (128, 0, 128) # Tím (Purple) báo quá giờ
            title_color = (255, 0, 255)

        # Vẽ nền sidebar
        self.draw_transparent_rect(img, w - panel_w, 0, panel_w, h, bg_color, 0.6)
        
        # Tiêu đề
        cv2.putText(img, "SOP MONITOR", (w - panel_w + 20, 40), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, title_color, 2)
        
        # Vẽ từng bước
        start_y = 100
        for i, step in enumerate(steps):
            color = self.COLOR_WAIT
            icon = "[ ]"
            
            if i < current_step_idx:
                color = self.COLOR_DONE
                icon = "[v]" # Đã xong
            elif i == current_step_idx:
                color = self.COLOR_ACTIVE
                if error_type:
                    color = (0, 0, 255) # Đỏ nếu có lỗi
                icon = ">>>" # Đang làm
                
                # Vẽ thanh tiến trình nhỏ dưới bước đang làm
                ratio = sop_status['timer_ratio']
                if ratio > 0:
                    bar_w = int((panel_w - 40) * ratio)
                    cv2.rectangle(img, (w - panel_w + 20, start_y + 10), 
                                 (w - panel_w + 20 + bar_w, start_y + 15), color, -1)

            text = f"{icon} {step['description']}"
            cv2.putText(img, text, (w - panel_w + 20, start_y), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1)
            start_y += 50

        # Trạng thái tổng
        status_text = sop_status['status']
        cv2.putText(img, status_text, (w - panel_w + 20, h - 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 255), 1)
        
    def draw_fatal_error_modal(self, img, error_details, instructions, countdown):
        h, w, _ = img.shape
        
        # 1. Làm tối toàn bộ màn hình
        self.draw_transparent_rect(img, 0, 0, w, h, (0, 0, 0), 0.85)
        
        # 2. Vẽ khung Warning trung tâm
        box_w, box_h = 600, 400
        box_x = (w - box_w) // 2
        box_y = (h - box_h) // 2
        
        # Viền đỏ
        cv2.rectangle(img, (box_x, box_y), (box_x + box_w, box_y + box_h), self.COLOR_FATAL, 3)
        self.draw_transparent_rect(img, box_x, box_y, box_w, box_h, (20, 20, 50), 0.9)
        
        # 3. Tiêu đề Cảnh báo
        cv2.putText(img, "!!! CANH BAO SAI QUY TRINH !!!", (box_x + 80, box_y + 50), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        
        # 4. Chi tiết lỗi
        cv2.putText(img, f"Error: {error_details}", (box_x + 20, box_y + 90), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 165, 255), 2)
        
        # 5. Kẻ ngang phân cách
        cv2.line(img, (box_x + 20, box_y + 110), (box_x + box_w - 20, box_y + 110), (100, 100, 100), 1)
        
        # 6. Hiển thị hướng dẫn (Text Wrap thủ công)
        text_y = box_y + 140
        cv2.putText(img, "HUONG DAN THAO TAC DUNG:", (box_x + 20, text_y), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 1)
        text_y += 30
        
        for line in instructions:
            cv2.putText(img, line, (box_x + 20, text_y), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            text_y += 25
            
        # 7. Đếm ngược thoát
        cv2.putText(img, f"HE THONG SE THOAT SAU: {countdown:.1f}s", (box_x + 150, box_y + box_h - 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)