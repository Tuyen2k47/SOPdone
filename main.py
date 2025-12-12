# main.py
import cv2
from src.config import MODEL_PATH, VIDEO_SOURCE
from src.vision_engine import VisionEngine
from src.sop_engine import SOPEngine
from src.interaction import InteractionEngine 
from src.ui_drawer import UIDrawer

def main():
    vision = VisionEngine(MODEL_PATH)
    sop_engine = SOPEngine("data/sop_rulesv3.json")
    inter_engine = InteractionEngine() 
    ui = UIDrawer()
    
    window_name = "SOP AI Supervisor - Training Mode"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    
    # Lấy nhãn mục tiêu ban đầu
    current_target_label = sop_engine.steps[sop_engine.current_step_index]['target_object']
    
    stream = vision.process_stream(VIDEO_SOURCE)
    
    try:
        for frame, objects, hands in stream:
            # Nếu chưa xong và chưa lỗi fatal, update target
            if not sop_engine.is_completed and not sop_engine.fatal_error_mode:
                 current_target_label = sop_engine.steps[sop_engine.current_step_index]['target_object']
            
            relevant_objects = [obj for obj in objects if obj['label'] == current_target_label]
            active_interactions = inter_engine.process(relevant_objects, hands)

            # --- UPDATE LOGIC SOP ---
            sop_status = sop_engine.update(active_interactions)
            
            # --- KIỂM TRA TÍN HIỆU THOÁT ---
            if sop_status.get('signal') == "EXIT_APP":
                print("[SYSTEM] Force Exit due to SOP Error.")
                break # Thoát vòng lặp camera -> Kết thúc chương trình
            
            # --- VẼ GIAO DIỆN ---
            if sop_status.get('signal') == "SHOW_FATAL_ERROR":
                # Chỉ vẽ Modal Cảnh báo
                ui.draw_fatal_error_modal(
                    frame, 
                    sop_status['error_details'], 
                    sop_status['instructions'], 
                    sop_status['countdown']
                )
            else:
                # Vẽ bình thường (Box, Sidebar)
                for obj in relevant_objects:
                    is_active = any(i['item_label'] == obj['label'] for i in active_interactions)
                    color = (0, 0, 255) if is_active else (255, 255, 0)
                    ui.draw_corner_rect(frame, obj['bbox'], color, thickness=2)
                    cv2.putText(frame, obj['label'], (obj['bbox'][0], obj['bbox'][1]-10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
                
                # Vẽ tay debug
                for hand in hands:
                    p1 = hand['thumb_tip']
                    p2 = hand['index_tip']
                    cx, cy = (p1[0]+p2[0])//2, (p1[1]+p2[1])//2
                    cv2.circle(frame, (cx, cy), 5, (0, 0, 255), -1)

                ui.draw_sidebar(frame, sop_engine.steps, sop_engine.current_step_index, sop_status)

            cv2.imshow(window_name, frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    except Exception as e:
        print(f"Error: {e}")
    finally:
        cv2.destroyAllWindows()
        if not sop_engine.is_completed:
            sop_engine.save_report()

if __name__ == "__main__":
    main()