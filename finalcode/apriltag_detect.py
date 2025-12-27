import cv2
import apriltag
import numpy as np
import time
import serial  # 导入 serial 模块

class ApriltagDetect:
    def __init__(self):
        self.at_detector = apriltag.Detector(apriltag.DetectorOptions(families='tag36h11', quad_decimate=1.5,))
        self.tag_id = 5  # 初始化tag_id为-1，表示没有检测到任何标签

        # 初始化串口通信
        self.ser = serial.Serial('/dev/ttyUSB0', 115200, timeout=0.5)  # 根据实际串口设备和波特率修改
        time.sleep(2)  # 等待串口初始化

    def update_frame(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        tags = self.at_detector.detect(gray)

        self.tag_id = 5  # 重置tag_id为5
        self.x = 0        # 初始化x坐标
        self.y = 0        # 初始化y坐标

        if tags:
            tag = tags[0]  # 获取第一个检测到的标签
            self.tag_id = tag.tag_id
            self.x = int(tag.center[0])  # 获取x坐标
            self.y = int(tag.center[1])  # 获取y坐标

            # 绘制检测结果
            cv2.circle(frame, tuple(tag.corners[0].astype(int)), 4, (255, 0, 0), 2)
            cv2.circle(frame, tuple(tag.corners[1].astype(int)), 4, (255, 0, 0), 2)
            cv2.circle(frame, tuple(tag.corners[2].astype(int)), 4, (255, 0, 0), 2)
            cv2.circle(frame, tuple(tag.corners[3].astype(int)), 4, (255, 0, 0), 2)

        # 发送数据///if
        #if self.tag_id == 2:
        self.send_data(self.x, self.y, self.tag_id)
        

    def send_data(self, x, y, tag_id):
        # 格式化数据，确保 x 和 y 是整数
        data = "&x="+str(int(x))+"&y="+str(int(y))+"&type="+str(tag_id+1)+"&\r\n"
    
        # 发送十六进制头部 "AABB"6
        self.ser.write(bytes.fromhex("AABB"))
    
        # 发送 UTF-8 编码的数据
        self.ser.write(data.encode())
    
        # 打印发送的数据（去除末尾的换行符和回车符）
        print(f"Sent: {data.strip()}")
        
    def close_serial(self):
        self.ser.close()  # 关闭串口
   

if __name__ == '__main__':
    cap = cv2.VideoCapture(0)
    cap.set(3, 480)
    cap.set(4, 320)

    detector = ApriltagDetect()

    while True:
        ret, frame = cap.read()
        frame = cv2.rotate(frame,cv2.ROTATE_180)
        if not ret:
            print("Failed to read frame")
            break

        detector.update_frame(frame)

        cv2.imshow("Frame", frame)
        if cv2.waitKey(1) == ord('q'):
            break
        
    cap.release()
    cv2.destroyAllWindows()
    detector.close_serial()  # 关闭串口

