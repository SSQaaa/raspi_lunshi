#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import cv2
import apriltag
import numpy as np
import time
import serial
from threading import Thread, Lock
from queue import Queue
from up_controller import UpController

################ 全局变量设置 #######################
# 发送到电控端为 1可推，2可推（优先级1 > 2），3不可推，5什么都没有
my_color     =   1   # 我方颜色：1为蓝色，2为黄色
blue_id     =   1   # 蓝方能量块id+1
yellow_id   =   2   # 黄方能量块id+1
middle_id   =   0   # 中立能量块id+1

imshow_flag = False
lcdshow_flag = True

width, height = 640, 480
################ 全局变量设置 #######################

################ 规则设置 #######################
not_id = 0     # 不可以推的AprilTag的id
target_id = 0  # 目标AprilTag的id（要推的id）
if my_color == 1:    # 我方为蓝色
    not_id = blue_id   
    target_id = yellow_id
elif my_color == 2:  # 我方为黄色
    not_id = yellow_id
    target_id = blue_id
else:
    print("Error:队伍颜色设置错误")
    exit()
################ 规则设置 #######################

################ 串口发送设置 #######################
class SerialComm:
    def __init__(self, port='/dev/ck', baudrate=115200):
        self.ser = serial.Serial(port, baudrate, timeout=0.5)
        self.last_type = 5
        self.last_priority_time = time.time()
        self.priority_timeout = 0.5
        if lcdshow_flag:
            self.controller = UpController()
        time.sleep(2)

    def send(self, x, y, type_val):
        current_time = time.time()
        if current_time - self.last_priority_time > self.priority_timeout:
            self.last_type = 5

        if type_val <= self.last_type:
            self.last_priority_time = current_time
            data = f"&x={int(x)}&y={int(y)}&type={type_val}&\r\n"
            self.ser.write(bytes.fromhex("AABB"))
            self.ser.write(data.encode())
            print(f"Sent: {data.strip()}")
            if lcdshow_flag:
                version = str(type_val) + "|" + str(int(x))
                self.controller.lcd_display(version)
            self.last_type = type_val

    def close(self):
        self.ser.close()

################ 串口发送设置 #######################

################ 获取画面设置 #######################
class FrameGrabber:
    def __init__(self, start_index=0, end_index=20):
        self.start_index = start_index
        self.end_index = end_index
        self.current_index = self._find_available_camera()
        self.cap = self._init_camera(self.current_index)

        self.frame_queue = Queue(maxsize=1)
        self.running = True
        self.thread = Thread(target=self._grab_frames, daemon=True)
        self.thread.start()

    def _find_available_camera(self):
        for idx in range(self.start_index, self.end_index + 1):
            cap = cv2.VideoCapture(idx)
            if cap.isOpened():
                ret, frame = cap.read()
                cap.release()
                if ret:
                    print(f"Found available camera at index {idx}")
                    return idx
        print("No available camera found in the specified index range")
        return -1

    def _init_camera(self, index):
        if index == -1:
            return None
        cap = cv2.VideoCapture(index)
        if cap.isOpened():
            cap.set(3, 640)
            cap.set(4, 480)
            return cap
        else:
            print(f"Failed to open camera at index {index}")
            return None

    def _grab_frames(self):
        while self.running:
            try:
                if not self.cap or not self.cap.isOpened():
                    print("Camera disconnected, searching for available devices...")
                    self.current_index = self._find_available_camera()
                    self.cap = self._init_camera(self.current_index)
                    if not self.cap:
                        time.sleep(1)
                        continue

                ret, frame = self.cap.read()
                if not ret:
                    print(f"Failed to read frame from index {self.current_index}, retrying...")
                    self.cap.release()
                    self.cap = None
                    continue

                try:
                    while True:
                        self.frame_queue.get_nowait()
                except:
                    pass

                self.frame_queue.put(frame)

            except Exception as e:
                print(f"Frame grab error: {str(e)}")
                if self.cap:
                    self.cap.release()
                self.cap = None
                time.sleep(0.3)

    def get_frame(self):
        return self.frame_queue.get()

    def close(self):
        self.running = False
        self.thread.join()
        if self.cap and self.cap.isOpened():
            self.cap.release()
        print("Frame grabber closed")

################ 获取画面设置 #######################



################ Apriltag识别设置 #######################
class ApriltagDetector:
    def __init__(self, serial_comm):
        self.at_detector = apriltag.Detector(apriltag.DetectorOptions(families='tag36h11'))
        self.serial_comm = serial_comm
        self.frame_queue = Queue(maxsize=1)
        self.running = True
        self.thread = Thread(target=self._detect_loop, daemon=True)
        self.thread.start()
    
    def update_frame(self, frame):
        try:
            self.frame_queue.get_nowait()  # 尝试清空旧帧
        except:
            pass
        self.frame_queue.put(frame)

        
    def _detect_loop(self):       # apriltag检测
        while self.running:
            try:
                frame = self.frame_queue.get(timeout=0.1)
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                tags = self.at_detector.detect(gray)
                
                if tags:
                    for tag in tags:
                        for idx, corner in enumerate(tag.corners):
                            cv2.circle(frame, tuple(corner.astype(int)), 5, (0, 255, 0), -1)
                        if tag.tag_id == 0 :
                            x = int(tag.center[0])
                            y = int(tag.center[1])
                            self.serial_comm.send(x, y//2, 1)
                        elif tag.tag_id == target_id:
                            x = int(tag.center[0])
                            y = int(tag.center[1])
                            self.serial_comm.send(x, y//2, 2)
                        elif tag.tag_id == not_id:
                            x = int(tag.center[0])
                            y = int(tag.center[1])
                            self.serial_comm.send(x, y//2, 3)
                else:
                    self.serial_comm.send(0, 0, 5)      # 什么都没有的时候发送的数据

            except:
                continue
                
    def close(self):
        self.running = False
        self.thread.join()
################ Apriltag识别设置 #######################

################ main设置 #######################
if __name__ == '__main__':
    serial_comm = SerialComm()
    grabber = FrameGrabber()
    Apriltag_detector = ApriltagDetector(serial_comm)

    while True:
        frame = grabber.get_frame()
        frame = cv2.rotate(frame,cv2.ROTATE_180)
        height, width = frame.shape[:2]
        roi_height = int(height * 0.85)
        roi_frame = frame[int(height *0.15): height, 0: width]

        Apriltag_detector.update_frame(roi_frame)

        if imshow_flag:
            cv2.imshow("Apriltag_Detect", roi_frame)
            
            if cv2.waitKey(1) == ord('q'):
                break

    grabber.close()
    Apriltag_detector.close()
    serial_comm.close()
    cv2.destroyAllWindows()
