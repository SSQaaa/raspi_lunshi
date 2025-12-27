import cv2
import apriltag
import numpy as np
class ApriltagDetect:
    def __init__(self):
        # 初始化 AprilTag 检测器，并设置优化参数
        options = apriltag.DetectorOptions(
            families='tag36h11',  # 使用 tag36h11 家族
            nthreads=4,           # 使用多线程加速检测
            quad_decimate=1.0,    # 图像分辨率降低比例（值越大，分辨率越低）
            quad_sigma=0.5,       # 高斯模糊的 sigma 值，用于降噪
            refine_edges=True,    # 优化边缘检测
            debug=False           # 是否输出调试信息
        )
        self.at_detector = apriltag.Detector(options)
        self.tagid = -1  # 初始化 tagid

    def get_tag_id(self):
        return self.tagid

    def update_frame(self, frame):
        # 将图像转换为灰度图
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # 高斯模糊降噪
        gray = cv2.GaussianBlur(gray, (5, 5), 0)

        # 使用 AprilTag 检测器检测标记
        tags = self.at_detector.detect(gray)
        self.tagid = -1  # 重置 tagid

        # 遍历检测到的 AprilTag
        for tag in tags:
            self.tagid = tag.tag_id  # 更新 tagid

            # 绘制 AprilTag 的四个角点
            for corner in tag.corners:
                cv2.circle(frame, tuple(corner.astype(int)), 4, (255, 0, 0), 2)

            # 绘制 AprilTag 的边界框
            for idx in range(len(tag.corners)):
                cv2.line(frame, tuple(tag.corners[idx - 1].astype(int)), tuple(tag.corners[idx].astype(int)), (0, 255, 0), 2)

            # 在 AprilTag 中心显示 ID
            center = tuple(tag.center.astype(int))
            cv2.putText(frame, str(self.tagid), center, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)

        # 显示图像
        cv2.imshow("AprilTag Detection", frame)

    def start_detect(self):
        # 打开摄像头
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)  # 设置摄像头分辨率
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        while True:
            ret, frame = cap.read()
            if not ret:
                print("Failed to capture frame")
                break

            # 更新帧并检测 AprilTag
            self.update_frame(frame)

            # 按下 'q' 键退出
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        # 释放摄像头并关闭窗口
        cap.release()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    ad = ApriltagDetect()
    ad.start_detect()