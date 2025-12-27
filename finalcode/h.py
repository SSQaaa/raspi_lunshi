#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import cv2
import apriltag
import numpy as np
import time
import serial
from threading import Thread, Lock
from queue import Queue

imshow_flag = True

class SerialComm:
    def __init__(self, port=None, baudrate=115200):
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        self.lock = Lock()
        self.last_type = 0
        self.green_active = False
        self.running = True
        self.auto_detect = port is None
        self.connect()
        
        # 启动独立线程定时检查连接(每2秒检查一次)
        self.check_thread = Thread(target=self._check_connection, daemon=True)
        self.check_thread.start()
        
    def _check_connection(self):
        while self.running:
            try:
                if not self.ser or not self.ser.is_open:
                    self.connect()
            except Exception as e:
                print(f"Connection check error: {str(e)}")
            time.sleep(2)  # 每2秒检查一次
            
    def find_serial_port(self):
        """自动寻找可用的串口设备"""
        import glob
        ports = glob.glob('/dev/ttyUSB*') + glob.glob('/dev/ttyACM*')
        ports.sort()
        return ports[0] if ports else None

    def connect(self):
        try:
            # 关闭现有连接
            if self.ser and self.ser.is_open:
                self.ser.close()
                time.sleep(0.5)

            # 自动检测端口
            if self.auto_detect:
                new_port = self.find_serial_port()
                if new_port:
                    self.port = new_port
                    print(f"Auto-detected serial port: {self.port}")
                else:
                    print("No serial port found!")
                    return False

            if not self.port:
                print("No serial port specified!")
                return False

            # 建立新连接
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=5,
                write_timeout=5
            )
            time.sleep(2)  # 等待稳定
            return True
            
        except Exception as e:
            print(f"Serial connection error: {str(e)}")
            if self.auto_detect:
                print("Retrying with auto-detection...")
                time.sleep(1)
                return self.connect()  # 递归重试
            return False
        
    def send(self, x, y, type_val):
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                if not self.lock.acquire(timeout=0.1):
                    print("Warning: Failed to acquire serial lock")
                    return
                    
                # 强制检查并恢复串口连接
                if not self.ser or not self.ser.is_open:
                    print("Serial not connected, attempting to reconnect...")
                    self.connect()
                    if not self.ser or not self.ser.is_open:
                        print("Reconnect failed")
                        return
                    
                # 优先级规则: AprilTag(>3) > 绿色检测(3) > 默认(2)
                if type_val == 5:
                    self.green_active = True
                elif type_val != 6:  # AprilTag数据  #!=
                    self.green_active = False
                    
                if type_val == 6 and self.green_active:
                    return  # 忽略默认发送如果绿色检测仍活跃
            
            
                
                data = f"&x={int(x)}&y={int(y)}&type={type_val}&\r\n"
                self.ser.write(bytes.fromhex("AABB"))
                self.ser.write(data.encode())
                print(f"Sent: {data.strip()}")
                self.last_type = type_val
                return  # 发送成功则退出
                
            except serial.SerialException as e:
                print(f"Serial send error: {str(e)}, retrying... ({retry_count+1}/{max_retries})")
                if self.ser:
                    self.ser.close()
                self.connect()
                retry_count += 1
                time.sleep(0.5)
                
            except Exception as e:
                print(f"Unexpected error: {str(e)}")
                break
                
            finally:
                self.lock.release()
        
        print("Max retries reached, giving up this send")
            
    def reset_green(self):
        with self.lock:
            self.green_active = False
    
    def close(self):
        self.running = False
        if self.check_thread.is_alive():
            self.check_thread.join()
        if self.ser and self.ser.is_open:
            self.ser.close()

class FrameGrabber:
    def __init__(self):
        self.cap = cv2.VideoCapture(0)
        self.cap.set(3, 640)
        self.cap.set(4, 480)
        self.frame_queue = Queue(maxsize=1)
        self.running = True
        self.thread = Thread(target=self._grab_frames, daemon=True)
        self.thread.start()
        
    def _grab_frames(self):
        while self.running:
            try:
                # 检查摄像头是否打开
                if not self.cap.isOpened():
                    print("Camera disconnected, attempting to reconnect...")
                    self.cap.release()
                    self.cap = cv2.VideoCapture(1)
                    self.cap.set(3, 640)
                    self.cap.set(4, 480)
                    #s
                    #self.cap.set(cv2.CAP_PROP_AUTO_WB,0)
                    #self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE,1)
                    #self.cap.set(cv2.CAP_PROP_EXPOSURE,100)
                    time.sleep(1)  # 等待摄像头初始化
                    continue
                
                ret, frame = self.cap.read()
                if not ret:
                    print("Failed to read frame, retrying...")
                    time.sleep(0.5)
                    continue
                
                # 安全清空队列
                try:
                    while True:
                        self.frame_queue.get_nowait()
                except:
                    pass
                    
                # 放入新帧
                self.frame_queue.put(frame)
                
            except Exception as e:
                print(f"Frame grab error: {str(e)}")
                time.sleep(0.5)  # 增加错误恢复间隔
            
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
                mask = cv2.inRange(hsv, np.array([40,100,70]), np.array([80,255,200]))
                contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
                
                valid_contours = [cnt for cnt in contours 
                                if len(cv2.approxPolyDP(cnt, 0.02*cv2.arcLength(cnt,True),True)) >= 4]   # 轮廓角点数大于等于4
                if valid_contours and not self.has_tag0:
                    max_cnt = max(valid_contours, key=cv2.contourArea)
                    if cv2.contourArea(max_cnt) > 50:         # 轮廓面积大于300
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
                    if len(tags) == 1:
                        for tag in tags:
                            if tag.tag_id == 0:
                                
                                x = int(tag.center[0]) + offset_x
                                y = int(tag.center[1]) + offset_y
                                if x >= 100 and x <= 540:
                                    self.serial_comm.send(x, y, tag.tag_id+3)
                                    if tag.tag_id == 0 and self.green_detector:
                                        self.green_detector.has_tag0 = True
                                    break
                            if tag.tag_id == 1:
                                    x = int(tag.center[0]) + offset_x
                                    y = int(tag.center[1]) + offset_y
                                    self.serial_comm.send(x, y, tag.tag_id+3)
                                    if tag.tag_id == 1 and self.green_detector:
                                        self.green_detector.has_tag0 = True
                    if len(tags) >= 2:
                        #print(2)
                        if tags[0].tag_id + tags[1].tag_id == 1:
                            for tag in tags:
                                if tag.tag_id == 1:
                                    x = int(tag.center[0]) + offset_x
                                    y = int(tag.center[1]) + offset_y
                                    self.serial_comm.send(x, y, tag.tag_id+3)
                                    if self.green_detector:
                                        self.green_detector.has_tag0 = True
                                    break
                        else:
                            for tag in tags:
                                if tag.tag_id == 0:
                                    x = int(tag.center[0]) + offset_x
                                    y = int(tag.center[1]) + offset_y
                                    self.serial_comm.send(x, y, tag.tag_id+3)
                                    if self.green_detector:
                                        self.green_detector.has_tag0 = True
                                    break
                                if tag.tag_id == 1:
                                    x = int(tag.center[0]) + offset_x
                                    y = int(tag.center[1]) + offset_y
                                    self.serial_comm.send(x, y, tag.tag_id+3)
                                    if self.green_detector:
                                        self.green_detector.has_tag0 = True
                                    break

                else:
                    self.serial_comm.send(0, 0, 6)      # 不是id=0 的时候发送的数据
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
        roi_height = int(height * 0.85)
        roi_start_y = height - roi_height
        roi_left = 0
        roi_right = width - 0
        roi_frame = frame[roi_start_y:height, roi_left:roi_right]


        green_detector.update_frame(roi_frame)
        if imshow_flag:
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
        if imshow_flag:
            cv2.imshow("Box_Detect", green_frame)
        #cv2.imshow("Apriltag_Detect", roi_frame)
        
        if cv2.waitKey(1) == ord('q'):
            break

    grabber.close()
    green_detector.close()
    detector.close()
    serial_comm.close()
    cv2.destroyAllWindows()