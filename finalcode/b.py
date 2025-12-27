import cv2
import apriltag
import numpy as np
import time
import serial
from threading import Thread, Lock
from queue import Queue

class SerialComm:
    def __init__(self, port='/dev/car', baudrate=115200):
        self.ser = serial.Serial(port, baudrate, timeout=0.5)
        self.lock = Lock()
        self.last_type = 0
        self.green_active = False
        time.sleep(2)
        
    def send(self, x, y, type_val):
        with self.lock:
            # 优先级规则: AprilTag(>3) > 绿色检测(3) > 默认(2)
            if type_val == 5:
                self.green_active = True
            elif type_val != 4:  # AprilTag数据
                self.green_active = False
                
            if type_val == 4 and self.green_active:
                return  # 忽略默认发送如果绿色检测仍活跃
            
            data = f"&x={int(x)}&y={int(y)}&type={type_val}&\r\n"
            self.ser.write(bytes.fromhex("AABB"))
            self.ser.write(data.encode())
            print(f"Sent: {data.strip()}")
            self.last_type = type_val
            
    def reset_green(self):
        with self.lock:
            self.green_active = False
            
    def close(self):
        self.ser.close()

class FrameGrabber:
    def __init__(self):
        self.cap = cv2.VideoCapture(0)
        self.cap.set(3, 640)
        self.cap.set(4, 480)
        #
        self.cap.set(cv2.CAP_PROP_AUTO_WB,0)
        self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE,1)
        self.cap.set(cv2.CAP_PROP_EXPOSURE,100)
        #
        self.frame_queue = Queue(maxsize=1)
        self.running = True
        self.thread = Thread(target=self._grab_frames, daemon=True)
        self.thread.start()
        
    def _grab_frames(self):
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                print("Failed to read frame")
                break
            if not self.frame_queue.empty():
                self.frame_queue.get_nowait()
            self.frame_queue.put(frame)
            
    def get_frame(self):
        return self.frame_queue.get()
    
    def close(self):
        self.running = False
        self.thread.join()
        self.cap.release()

class GreenDetector:
    def __init__(self, serial_comm):
        self.serial_comm = serial_comm
        self.has_tag0 = False
        self.frame_queue = Queue(maxsize=1)
        self.result_queue = Queue(maxsize=1)
        self.running = True
        self.thread = Thread(target=self._detect_loop, daemon=True)
        self.thread.start()
        
    def update_frame(self, frame):
        if not self.frame_queue.empty():
            self.frame_queue.get_nowait()
        self.frame_queue.put(frame)
        
    def _detect_loop(self):    # 检测绿色
        while self.running:
            try:
                frame = self.frame_queue.get(timeout=0.1)
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                mask = cv2.inRange(hsv, np.array([35,110,50]), np.array([85,255,255]))
                contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
                
                valid_contours = [cnt for cnt in contours 
                                if len(cv2.approxPolyDP(cnt, 0.02*cv2.arcLength(cnt,True),True)) >= 4]   # 轮廓角点数大于等于4
                
                if valid_contours and not self.has_tag0:
                    max_cnt = max(valid_contours, key=cv2.contourArea)
                    if cv2.contourArea(max_cnt) > 300:         # 轮廓面积大于300
                        x, y, w, h = cv2.boundingRect(max_cnt)
                        cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                        self.serial_comm.send(x+w//2, y+h//2, 5)
                else:
                    self.serial_comm.reset_green()
                    
                if not self.result_queue.empty():
                    self.result_queue.get_nowait()
                self.result_queue.put(frame)
            except:
                continue
                
    def get_result(self):
        return self.result_queue.get()
    
    def close(self):
        self.running = False
        self.thread.join()

class ApriltagDetect:
    def __init__(self, serial_comm, green_detector=None):
        self.at_detector = apriltag.Detector(apriltag.DetectorOptions(families='tag36h11'))
        self.serial_comm = serial_comm
        self.green_detector = green_detector
        self.frame_queue = Queue(maxsize=1)
        self.running = True
        self.thread = Thread(target=self._detect_loop, daemon=True)
        self.thread.start()
        
    def update_frame(self, frame, roi_offset_x=0, roi_offset_y=0):
        if not self.frame_queue.empty():
            self.frame_queue.get_nowait()
        self.frame_queue.put((frame, roi_offset_x, roi_offset_y))
        
    def _detect_loop(self):       # apriltag检测
        while self.running:
            try:
                frame, offset_x, offset_y = self.frame_queue.get(timeout=0.1)
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                tags = self.at_detector.detect(gray)
                
                if tags:
                    tag = tags[0]
                    x = int(tag.center[0]) + offset_x
                    y = int(tag.center[1]) + offset_y
                    self.serial_comm.send(x, y, tag.tag_id+3)
                    if tag.tag_id == 0 and self.green_detector:
                        self.green_detector.has_tag0 = True
                else:
                    self.serial_comm.send(0, 0, 4)      # 不是id=0 的时候发送的数据
                    if self.green_detector:
                        self.green_detector.has_tag0 = False
            except:
                continue
                
    def close(self):
        self.running = False
        self.thread.join()

if __name__ == '__main__':
    serial_comm = SerialComm()
    grabber = FrameGrabber()
    green_detector = GreenDetector(serial_comm)
    detector = ApriltagDetect(serial_comm, green_detector)

    while True:
        frame = grabber.get_frame()
        frame = cv2.rotate(frame,cv2.ROTATE_180)
        
        height, width = frame.shape[:2]
        roi_height = int(height * 0.7)
        roi_start_y = height - roi_height
        roi_left = 0
        roi_right = width - 0
        roi_frame = frame[roi_start_y:height, roi_left:roi_right]


        green_detector.update_frame(roi_frame)
        green_frame = green_detector.get_result()
        
        roi_height, roi_width = roi_frame.shape[:2]
        """
        mask = np.zeros_like(roi_frame)  # 梯形掩码
        pts = np.array([
            [0, roi_height],
            [roi_width, roi_height],
            [3*roi_width//4, 0],
            [roi_width//4, 0]
        ])
        cv2.fillPoly(mask, [pts], (255,255,255))
        
        masked_roi = cv2.bitwise_and(roi_frame, mask)
        """
        detector.update_frame(roi_frame,roi_left, roi_start_y)
        
        cv2.imshow("Box_Detect", green_frame)
        #cv2.imshow("Apriltag_Detect", roi_frame)
        
        if cv2.waitKey(1) == ord('q'):
            break

    grabber.close()
    green_detector.close()
    detector.close()
    serial_comm.close()
    cv2.destroyAllWindows()
