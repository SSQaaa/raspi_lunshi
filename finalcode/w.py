#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import cv2
import numpy as np
from openvino.inference_engine import IECore
import time
import serial
import apriltag
from threading import Thread
from queue import Queue
from up_controller import UpController
import os
import sys
import subprocess
import gc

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

# ================ NSC2 重连 =================
def is_ncs2_connected():
    try:
        result = subprocess.run(['lsusb'], stdout=subprocess.PIPE)
        return b'Movidius' in result.stdout
    except Exception as e:
        print(f"USB检测异常: {e}")
        return False

def restart_program():
    print("🌀 重启程序以恢复 NCS2 通信...")
    python = sys.executable
    os.execl(python, python, *sys.argv)

def cleanup_resources():
    gc.collect()
    time.sleep(0.5)

def safe_load_model(xml_path, bin_path, max_retries=5):
    retries = 0
    while retries < max_retries:
        try:
            if not is_ncs2_connected():
                print("⚠️ NCS2 未连接，等待重试...")
                time.sleep(1)
                retries += 1
                continue

            ie = IECore()
            net = ie.read_network(model=xml_path, weights=bin_path)
            exec_net = ie.load_network(network=net, device_name="MYRIAD")
            input_blob = next(iter(net.input_info))
            output_blob = next(iter(net.outputs))
            input_shape = net.input_info[input_blob].input_data.shape
            print("✅ 模型加载成功")
            return ie, net, exec_net, input_blob, output_blob, input_shape
        except Exception as e:
            print(f"❌ 加载失败: {e}")
            cleanup_resources()
            retries += 1
            time.sleep(1)

    restart_program()

# ================ 串口通信类 ==================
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

# ================== 自动重连摄像头类 ==================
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

# ================== 图像预处理 ==================
def letterbox(img, new_shape=(320, 320), color=(114, 114, 114)):
    h, w = img.shape[:2]
    r = min(new_shape[0] / h, new_shape[1] / w)
    new_unpad = (int(round(w * r)), int(round(h * r)))
    dw = (new_shape[1] - new_unpad[0]) / 2
    dh = (new_shape[0] - new_unpad[1]) / 2

    img = cv2.resize(img, new_unpad, interpolation=cv2.INTER_LINEAR)
    top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
    left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
    img = cv2.copyMakeBorder(img, top, bottom, left, right, cv2.BORDER_CONSTANT, value=color)
    return img, r, dw, dh

# ================ YOLO解码函数 =================

def cluster_points(centers, distance_thresh=50):
    if len(centers) == 0:
        return []

    clustered = []
    used = np.zeros(len(centers), dtype=bool)

    for i in range(len(centers)):
        if used[i]:
            continue
        group = [centers[i]]
        used[i] = True
        for j in range(i + 1, len(centers)):
            if not used[j]:
                dist = np.linalg.norm(centers[i] - centers[j])
                if dist < distance_thresh:
                    group.append(centers[j])
                    used[j] = True
        group = np.array(group)
        avg_point = np.mean(group, axis=0).astype(int)
        clustered.append(avg_point)

    return clustered

def nms_numpy(boxes, scores, iou_threshold=0.45):

    x1 = boxes[:, 0]
    y1 = boxes[:, 1]
    x2 = boxes[:, 2]
    y2 = boxes[:, 3]
    areas = (x2 - x1) * (y2 - y1)
    order = scores.argsort()[::-1]

    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(i)
        if order.size == 1:
            break

        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])

        w = np.maximum(0.0, xx2 - xx1)
        h = np.maximum(0.0, yy2 - yy1)
        inter = w * h
        iou = inter / (areas[i] + areas[order[1:]] - inter)

        inds = np.where(iou <= iou_threshold)[0]
        order = order[inds + 1]  # 保留未被抑制的索引

    return np.array(keep, dtype=np.int32)

def decode_yolo_output(output, conf_thres=0.1):

    preds = output[0]  # shape: (N, 6)

    # 置信度过滤
    obj_conf = preds[:, 4]
    cls_conf = preds[:, 5]
    conf = obj_conf * cls_conf
    mask = conf > conf_thres
    if not np.any(mask):
        return np.empty((0, 4)), np.array([]), np.array([])

    # 过滤预测框
    preds = preds[mask]
    conf = conf[mask]

    # 坐标解码：x_center, y_center, width, height -> x1, y1, x2, y2
    x, y, w, h = preds[:, 0], preds[:, 1], preds[:, 2], preds[:, 3]
    x1 = x - w / 2
    y1 = y - h / 2
    x2 = x + w / 2
    y2 = y + h / 2
    boxes = np.stack([x1, y1, x2, y2], axis=1)

    # 单类任务，全部 class_id = 0
    class_ids = np.zeros(len(boxes), dtype=np.int32)

    return boxes, conf, class_ids



def main():
    serial_comm = SerialComm()
    apriltag_detector = apriltag.Detector(apriltag.DetectorOptions(families='tag36h11'))

    model_xml = "/home/pi/Desktop/best_wheel74.xml"
    model_bin = "/home/pi/Desktop/best_wheel74.bin"

    ie, net, exec_net, input_blob, output_blob, input_shape = safe_load_model(model_xml, model_bin)
    _, _, h, w = input_shape

    frame_grabber = FrameGrabber()
    fail_count = 0
    MAX_FAILS = 5

    try:
        while True:
            try:
                frame = frame_grabber.get_frame()
                frame = cv2.rotate(frame,cv2.ROTATE_180)
                roi = frame[int(frame.shape[0] * 0.15):, :]
                gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                april_start = time.time()
                tags = apriltag_detector.detect(gray)
                april_end = time.time()
                april_time_ms = (april_end - april_start) * 1000
                detected_april = False
                if tags:
                    for tag in tags:
                        x, y = int(tag.center[0]), int(tag.center[1])
                        if tag.tag_id == 0:
                            serial_comm.send(x, y, 1)
                        elif tag.tag_id == target_id:
                            serial_comm.send(x, y, 2)
                        elif tag.tag_id == not_id:
                            serial_comm.send(x, y, 3)
                        detected_april = True
                        if imshow_flag:
                            for corner in tag.corners:
                                cv2.circle(roi, tuple(corner.astype(int)), 5, (0,255,0), -1)
                if not detected_april:
                    serial_comm.send(0, 0, 5)

                img, ratio, dw, dh = letterbox(roi, (w, h))
                blob = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).transpose(2, 0, 1)
                blob = blob[np.newaxis, ...].astype(np.float32) / 255.0

                yolo_start = time.time()
                outputs = exec_net.infer(inputs={input_blob: blob})
                yolo_end = time.time()
                yolo_time_ms = (yolo_end - yolo_start) * 1000

                raw_output = outputs[output_blob]
                boxes, scores, _ = decode_yolo_output(raw_output)

                best_cluster = None
                best_score = -1
                best_rect = None

                if len(boxes):
                    indices = nms_numpy(boxes, scores, iou_threshold=0.45)
                    cluster_data = []
                    used = np.zeros(len(indices), dtype=bool)

                    for i in range(len(indices)):
                        if used[i]:
                            continue
                        idx_i = indices[i]
                        xi1, yi1, xi2, yi2 = boxes[idx_i]
                        xi1 = int((xi1 - dw) / ratio)
                        yi1 = int((yi1 - dh) / ratio)
                        xi2 = int((xi2 - dw) / ratio)
                        yi2 = int((yi2 - dh) / ratio)
                        center_i = np.array([(xi1 + xi2) // 2, (yi1 + yi2) // 2])
                        group_points = [center_i]
                        group_scores = [scores[idx_i]]
                        group_boxes = [((xi1, yi1), (xi2, yi2))]
                        used[i] = True
                        for j in range(i + 1, len(indices)):
                            if used[j]: continue
                            idx_j = indices[j]
                            xj1, yj1, xj2, yj2 = boxes[idx_j]
                            xj1 = int((xj1 - dw) / ratio)
                            yj1 = int((yj1 - dh) / ratio)
                            xj2 = int((xj2 - dw) / ratio)
                            yj2 = int((yj2 - dh) / ratio)
                            center_j = np.array([(xj1 + xj2) // 2, (yj1 + yj2) // 2])
                            dist = np.linalg.norm(center_i - center_j)
                            if dist < 100:
                                group_points.append(center_j)
                                group_scores.append(scores[idx_j])
                                group_boxes.append(((xj1, yj1), (xj2, yj2)))
                                used[j] = True

                        avg_point = np.mean(group_points, axis=0).astype(int)
                        max_score = max(group_scores)
                        cluster_data.append((group_points, avg_point, max_score, group_boxes))

                    if cluster_data:
                        cluster_data.sort(key=lambda x: x[2], reverse=True)
                        _, best_center, best_score, best_boxes = cluster_data[0]
                        best_cluster = best_center
                        x1 = min(b[0][0] for b in best_boxes)
                        y1 = min(b[0][1] for b in best_boxes)
                        x2 = max(b[1][0] for b in best_boxes)
                        y2 = max(b[1][1] for b in best_boxes)
                        best_rect = ((x1, y1), (x2, y2))

                if best_cluster is not None:
                    serial_comm.send(best_cluster[0], best_cluster[1], 4)
                    if imshow_flag:
                        cv2.circle(roi, tuple(best_cluster), 6, (255, 0, 0), -1)
                        cv2.rectangle(roi, best_rect[0], best_rect[1], (0, 255, 0), 2)
                        cv2.putText(roi, f"{best_score:.2f}", (best_cluster[0]+10, best_cluster[1]),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

                if imshow_flag:
                    cv2.putText(roi, f"YOLO: {yolo_time_ms:.1f} ms", (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                    cv2.putText(roi, f"April: {april_time_ms:.1f} ms", (10, 60),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 100), 2)
                    cv2.imshow("Detection", roi)
                    if cv2.waitKey(1) == ord('q'):
                        break

                fail_count = 0

            except Exception as e:
                print(f"❌ 推理异常: {e}")
                fail_count += 1
                if fail_count >= MAX_FAILS:
                    restart_program()
                else:
                    cleanup_resources()
                    ie, net, exec_net, input_blob, output_blob, input_shape = safe_load_model(model_xml, model_bin)

    finally:
        frame_grabber.close()
        serial_comm.close()
        cv2.destroyAllWindows()

if __name__ == '__main__':
    main()
