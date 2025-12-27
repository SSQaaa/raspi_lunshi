import cv2
import apriltag
import numpy as np
import time
import serial
from threading import Thread, Lock
from queue import Queue

class ApriltagDetect:
    def __init__(self):
        self.at_detector = apriltag.Detector(apriltag.DetectorOptions(families='tag36h11', quad_decimate=1.5))
        self.tag_id = 1  # 初始化tag_id为-1，表示没有检测到任何标签
        self.x = 0
        self.y = 0
        self.lock = Lock()
        self.frame_queue = Queue(maxsize=1)  # 只保留最新帧
        self.running = True

        # 初始化串口通信
        self.ser = serial.Serial('/dev/car', 115200, timeout=0.5)  # 根据实际串口设备和波特率修改
        time.sleep(2)  # 等待串口初始化

        # 启动工作线程
        self.worker_thread = Thread(target=self._worker, daemon=True)
        self.worker_thread.start()

    def update_frame(self, frame, roi_offset_x=0, roi_offset_y=0):
        # 只将最新帧放入队列，丢弃旧帧
        if not self.frame_queue.empty():
            try:
                self.frame_queue.get_nowait()
            except:
                pass
        self.frame_queue.put((frame, roi_offset_x, roi_offset_y))


    def _worker(self):
        while self.running:
            try:
                frame, roi_offset_x, roi_offset_y = self.frame_queue.get(timeout=0.1)
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                tags = self.at_detector.detect(gray)

                tag_id = 1
                x = 0
                y = 0

                if tags:
                    tag = tags[0]  # 获取第一个检测到的标签
                    tag_id = tag.tag_id
                    x = int(tag.center[0]) + roi_offset_x
                    y = int(tag.center[1]) + roi_offset_y
                    """
                    # 绘制检测结果
                    cv2.circle(frame, tuple(tag.corners[0].astype(int)), 4, (255, 0, 0), 2)
                    cv2.circle(frame, tuple(tag.corners[1].astype(int)), 4, (255, 0, 0), 2)
                    cv2.circle(frame, tuple(tag.corners[2].astype(int)), 4, (255, 0, 0), 2)
                    cv2.circle(frame, tuple(tag.corners[3].astype(int)), 4, (255, 0, 0), 2)
                    """
                # 更新共享变量
                with self.lock:
                    self.tag_id = tag_id
                    self.x = x
                    self.y = y

                # 发送数据
                self.send_data(x, y, tag_id)
            except:
                continue

    def send_data(self, x, y, tag_id):
        # 格式化数据，确保 x 和 y 是整数
        data = "&x="+str(int(x))+"&y="+str(int(y))+"&type="+str(tag_id+3)+"&\r\n"
        
            # 发送十六进制头部 "AABB"6
        self.ser.write(bytes.fromhex("AABB"))
        
            # 发送 UTF-8 编码的数据
        self.ser.write(data.encode())
    
        # 打印发送的数据（去除末尾的换行符和回车符）
        print(f"Sent: {data.strip()}")


    def close_serial(self):
        self.running = False
        if self.worker_thread.is_alive():
            self.worker_thread.join()
        self.ser.close()  # 关闭串口

if __name__ == '__main__':
    cap = cv2.VideoCapture(0)
    cap.set(3, 640)
    cap.set(4, 480)

    detector = ApriltagDetect()

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Failed to read frame")
            break
        if ret:
    
            frame = cv2.rotate(frame,cv2.ROTATE_180)

        height, width = frame.shape[:2]
        roi_height = int(height * 0.8)  # 下方50%高度
        roi_start_y = height - roi_height
        roi_left = 0 # 左边裁剪15像素
        roi_right = width - 0  # 右边裁剪15像素
        roi_frame = frame[roi_start_y:height, roi_left:roi_right]  # 应用ROI
        
        # 在ROI区域内创建梯形掩码
        roi_height, roi_width = roi_frame.shape[:2]
        """
        mask = np.zeros_like(roi_frame)
        pts = np.array([
            [0, roi_height],  # 左下
            [roi_width, roi_height],  # 右下
            [7*roi_width//10, 0],  # 右上
            [3*roi_width//10, 0]  # 左上
        ])
        cv2.fillPoly(mask, [pts], (255,255,255))
        
        # 应用梯形掩码
        masked_roi = cv2.bitwise_and(roi_frame, mask)
        """
        detector.update_frame(roi_frame, roi_left, roi_start_y)  # 传递ROI偏移量
        
        # 显示原始画幅
        # cv2.rectangle(frame, (roi_left, roi_start_y), (roi_right, height), (0,255,0), 2)  # 标记ROI区域

        cv2.imshow("Frame", roi_frame)
        if cv2.waitKey(1) == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    detector.close_serial()  # 关闭串口su