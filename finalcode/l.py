# coding: utf-8

import cv2
import numpy as np
from openvino.inference_engine import IECore, IENetwork
import time
import serial
import apriltag
from threading import Thread
from queue import Queue
from up_controller import UpController

################ 全局变量设置 #######################
# 发送到电控端为 1可推，2可推（优先级1 > 2），3不可推，4什么都没有
my_color     =   2   # 我方颜色：1为蓝色，2为黄色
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
def sigmoid(x):
    return 1 / (1 + np.exp(-x))

def decode_yolo_output(output, conf_thres=0.1, stride=8):
    anchors = np.array([[10,13], [16,30], [33,23]], dtype=np.float32)
    bs, na, ny, nx, no = output.shape
    output = output[0]
    grid_y, grid_x = np.meshgrid(np.arange(ny), np.arange(nx), indexing='ij')
    grid = np.stack([grid_x, grid_y], axis=-1)

    boxes, scores, class_ids = [], [], []

    for a in range(na):
        pred = output[a]
        xy = (sigmoid(pred[..., :2]) * 2 - 0.5 + grid) * stride
        wh = (sigmoid(pred[..., 2:4]) * 2) ** 2 * anchors[a]
        obj_conf = sigmoid(pred[..., 4])
        cls_conf = sigmoid(pred[..., 5])
        final_conf = obj_conf * cls_conf

        mask = final_conf > conf_thres
        if np.any(mask):
            xy = xy[mask]
            wh = wh[mask]
            box = np.concatenate([xy - wh / 2, xy + wh / 2], axis=1)
            boxes.append(box)
            scores.append(final_conf[mask])
            class_ids.append(np.zeros_like(final_conf[mask], dtype=np.int32))

    if boxes:
        return np.vstack(boxes), np.concatenate(scores), np.concatenate(class_ids)
    else:
        return np.empty((0, 4)), np.array([]), np.array([])

# ================== 主程序 =====================
def main():
    serial_comm = SerialComm()
    apriltag_detector = apriltag.Detector(apriltag.DetectorOptions(families='tag36h11'))

    ie = IECore()
    model_xml = "/home/pi/Desktop/best_wheel3.xml"
    model_bin = "/home/pi/Desktop/best_wheel3.bin"
    net = IENetwork(model=model_xml, weights=model_bin)
    exec_net = ie.load_network(network=net, device_name="MYRIAD")

    input_blob = next(iter(net.input_info))
    output_blob = next(iter(net.outputs))
    input_shape = net.input_info[input_blob].input_data.shape
    _, _, h, w = input_shape

    frame_grabber = FrameGrabber()

    try:
        while True:
            frame = frame_grabber.get_frame()
            frame = cv2.rotate(frame,cv2.ROTATE_180)
            roi = frame[int(frame.shape[0] * 0.3):, :]

            # ==== Apriltag 检测 ====
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            april_start = time.time()
            tags = apriltag_detector.detect(gray)
            april_end = time.time()
            april_time_ms = (april_end - april_start) * 1000

            detected_april = False
            if tags:
                for tag in tags:
                    x, y = int(tag.center[0]), int(tag.center[1])
                    if tag.tag_id == middle_id:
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

            # ==== YOLO 推理 ====
            img, ratio, dw, dh = letterbox(roi, (w, h))
            blob = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).transpose(2,0,1)
            blob = blob[np.newaxis, ...].astype(np.float32) / 255.0

            yolo_start = time.time()
            outputs = exec_net.infer(inputs={input_blob: blob})
            yolo_end = time.time()
            yolo_time_ms = (yolo_end - yolo_start) * 1000

            raw_output = outputs[output_blob]
            boxes, scores, _ = decode_yolo_output(raw_output)

            if len(boxes):
                indices = cv2.dnn.NMSBoxes(boxes.tolist(), scores.tolist(), 0.1, 0.1)
                for i in indices.flatten():
                    x1, y1, x2, y2 = boxes[i]
                    x1 = int((x1 - dw) / ratio)
                    y1 = int((y1 - dh) / ratio)
                    x2 = int((x2 - dw) / ratio)
                    y2 = int((y2 - dh) / ratio)
                    cx, cy = (x1 + x2)//2, (y1 + y2)//2
                    serial_comm.send(cx, cy, 4)
                    if imshow_flag:
                        cv2.putText(roi, f"{scores[i]:.2f}", (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                        cv2.rectangle(roi, (x1,y1), (x2,y2), (0,255,0), 2)

            if imshow_flag:
                cv2.putText(roi, f"YOLO: {yolo_time_ms:.1f} ms", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                cv2.putText(roi, f"April: {april_time_ms:.1f} ms", (10, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 100), 2)
                cv2.imshow("Detection", roi)

                if cv2.waitKey(1) == ord('q'):
                    break

    finally:
        frame_grabber.close()
        serial_comm.close()
        cv2.destroyAllWindows()

if __name__ == '__main__':
    main()
