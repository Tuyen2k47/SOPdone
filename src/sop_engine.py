# src/sop_engine.py
import json
import time
import os
from datetime import datetime
from src.config import (
    REQUIRED_TOUCH_FRAMES, 
    MIN_WORK_DURATION, 
    HAND_OFF_TIMEOUT,
    MAX_STEP_IDLE_TIME,
    FATAL_ERROR_WAIT_TIME
)

class SOPEngine:
    def __init__(self, rules_path):
        with open(rules_path, 'r') as f:
            data = json.load(f)
            self.steps = data['steps']
            self.process_name = data['process_name']
            
        self.current_step_index = 0 
        self.is_completed = False
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.report_logs = []
        self.REPORT_FOLDER = "reports"
        
        # State Machine
        self.state = "WAITING_HAND" 
        self.consecutive_touch_frames = 0 
        self.start_work_time = 0          
        self.last_touch_time = 0    
        
        self.wait_start_time = time.time()
        self.error_timer = 0    
        self.timeout_logged = False 
        self.last_wrong_obj_log = 0 

        # Biến quản lý Lỗi Nghiêm Trọng (Fatal Error)
        self.fatal_error_mode = False
        self.fatal_error_start_time = 0
        self.fatal_error_details = ""
        self.fatal_instruction = []

    def _trigger_fatal_error(self, error_type, details, step_id):
        """Kích hoạt chế độ lỗi nghiêm trọng"""
        self.fatal_error_mode = True
        self.fatal_error_start_time = time.time()
        self.fatal_error_details = f"{error_type}: {details}"
        
        current_step_data = self.steps[self.current_step_index]
        self.fatal_instruction = current_step_data.get('instructions', ["Khong co huong dan cu the."])
        
        # Ghi log thất bại
        self._log_event(result="FAIL", error_type=error_type, details=details)

    def _log_event(self, result, error_type=None, duration=0.0, details=""):
        # (Giữ nguyên logic cũ, chỉ copy lại để đảm bảo tính toàn vẹn class nếu cần)
        if self.current_step_index < len(self.steps):
            current_step = self.steps[self.current_step_index]
            step_id = current_step['step_id']
            target = current_step['target_object']
        else:
            step_id = "DONE"
            target = "NONE"

        log_entry = {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "step_id": step_id,
            "target_object": target,
            "result": result,           
            "error_type": error_type,  
            "duration": round(duration, 2),
            "details": details
        }
        self.report_logs.append(log_entry)
        print(f"[LOG] {result} - {error_type if error_type else ''} - {details}")

    def update(self, current_interactions):
        if self.is_completed:
            return {"status": "COMPLETED", "signal": "DONE"}

        # [NEW] XỬ LÝ TRẠNG THÁI FATAL ERROR (LỖI NGHIÊM TRỌNG)
        if self.fatal_error_mode:
            elapsed = time.time() - self.fatal_error_start_time
            remaining = FATAL_ERROR_WAIT_TIME - elapsed
            
            if remaining <= 0:
                return {
                    "signal": "EXIT_APP", # Tín hiệu thoát app
                    "status": "SESSION TERMINATED",
                    "error": "FATAL"
                }
            
            return {
                "signal": "SHOW_FATAL_ERROR", # Tín hiệu vẽ bảng cảnh báo
                "error_details": self.fatal_error_details,
                "instructions": self.fatal_instruction,
                "countdown": remaining,
                "step_id": self.steps[self.current_step_index]['step_id']
            }

        # --- LOGIC BÌNH THƯỜNG ---
        current_step = self.steps[self.current_step_index]
        target_label = current_step['target_object']
        now = time.time()

        # 1. CHECK SAI VẬT THỂ (WRONG OBJECT) -> GÂY LỖI NGHIÊM TRỌNG
        wrong_interactions = [i['item_label'] for i in current_interactions if i['item_label'] != target_label]
        if wrong_interactions:
            self._trigger_fatal_error(
                error_type="WRONG_OBJECT", 
                details=f"Cam nham: {wrong_interactions[0]}",
                step_id=current_step['step_id']
            )
            return self.update(current_interactions) # Gọi đệ quy để trả về ngay trạng thái lỗi

        # 2. CHECK QUÁ NHANH (TOO FAST) -> Cảnh báo nhẹ (chưa fatal ngay, tùy logic bạn)
        # Giữ nguyên logic cũ cho Too Fast (chỉ warning)
        if (now - self.error_timer) < 2.0:
             return {
                "step_id": current_step['step_id'],
                "description": current_step['description'],
                "status": "FAIL: TOO FAST!",
                "timer_ratio": 0.0,
                "error": "TOO_SHORT",
                "signal": "WARNING"
            }

        is_being_touched = any(inter['item_label'] == target_label for inter in current_interactions)
        status_msg = f"WAITING: {target_label}"
        timer_ratio = 0.0

        if self.state == "WAITING_HAND":
            idle_duration = now - self.wait_start_time
            if is_being_touched:
                self.consecutive_touch_frames += 1
                if self.consecutive_touch_frames >= REQUIRED_TOUCH_FRAMES:
                    self.state = "WORKING"
                    self.start_work_time = now - (REQUIRED_TOUCH_FRAMES * 0.03)
                    self.last_touch_time = now
            else:
                self.consecutive_touch_frames = 0
                # CHECK TIMEOUT -> GÂY LỖI NGHIÊM TRỌNG
                if idle_duration > MAX_STEP_IDLE_TIME:
                    self._trigger_fatal_error(
                        error_type="TIMEOUT", 
                        details="Qua thoi gian quy dinh",
                        step_id=current_step['step_id']
                    )
                    return self.update(current_interactions)
                else:
                    countdown = MAX_STEP_IDLE_TIME - idle_duration
                    status_msg = f"WAITING... ({countdown:.0f}s)"

        elif self.state == "WORKING":
            work_duration = self.last_touch_time - self.start_work_time
            if is_being_touched:
                self.last_touch_time = now
                status_msg = f"WORKING... ({work_duration:.1f}s)"
                timer_ratio = min(work_duration / MIN_WORK_DURATION, 1.0)
            else:
                idle_time = now - self.last_touch_time
                if idle_time > HAND_OFF_TIMEOUT:
                    if work_duration > MIN_WORK_DURATION:
                        self._complete_step(current_step, work_duration)
                        status_msg = "PASSED"
                    else:
                        # Lỗi nhả tay quá sớm -> Warning nhẹ
                        self._log_event(result="FAIL", error_type="TOO_SHORT", duration=work_duration)
                        self.state = "WAITING_HAND"
                        self.error_timer = now
                        self.wait_start_time = now
                        return {
                            "step_id": current_step['step_id'],
                            "description": current_step['description'],
                            "status": "FAIL: TOO FAST!",
                            "timer_ratio": 0.0,
                            "error": "TOO_SHORT",
                            "signal": "WARNING"
                        }
                else:
                    countdown = HAND_OFF_TIMEOUT - idle_time
                    status_msg = f"VERIFYING... ({countdown:.1f}s)"
                    timer_ratio = countdown / HAND_OFF_TIMEOUT

        return {
            "step_id": current_step['step_id'],
            "description": current_step['description'],
            "status": status_msg,
            "timer_ratio": timer_ratio,
            "error": None,
            "signal": "NORMAL"
        }

    def _complete_step(self, step_info, duration):
        self._log_event(result="PASS", duration=duration, details="Step completed")
        self.current_step_index += 1
        self.state = "WAITING_HAND"
        self.consecutive_touch_frames = 0
        self.wait_start_time = time.time()
        
        if self.current_step_index >= len(self.steps):
            self.is_completed = True
            self.save_report()

    def save_report(self):
        os.makedirs(self.REPORT_FOLDER, exist_ok=True)
        filename = f"report_{self.session_id}.json"
        full_path = os.path.join(self.REPORT_FOLDER, filename)
        
        final_data = {
            "session_id": self.session_id,
            "process_name": self.process_name,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "total_steps_defined": len(self.steps),
            # Thống kê nhanh
            "summary_stats": {
                "total_pass": sum(1 for log in self.report_logs if log['result'] == 'PASS'),
                "total_fail": sum(1 for log in self.report_logs if log['result'] == 'FAIL')
            },
            "detailed_logs": self.report_logs
        }
        
        with open(full_path, 'w') as f:
            json.dump(final_data, f, indent=4)
        print(f"[SYSTEM] Report saved: {full_path}")