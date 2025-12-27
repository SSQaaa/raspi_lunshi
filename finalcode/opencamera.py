import time
import cv2


# 获取摄像头参数列表
def get_param():
    for i in range(47):
        print("No.={} parameter={}".format(i, video.get(i)))

if __name__ == '__main__':
    video = cv2.VideoCapture(0)
    # video.set(6, cv2.VideoWriter.fourcc('M', 'J', 'P', 'G'))
    
    # video.set(cv2.CAP_PROP_FRAME_WIDTH, 640) # 宽度
    # video.set(cv2.CAP_PROP_FRAME_HEIGHT, 480) # 高度
    # video.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)  # 宽度
    # video.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)  # 高度
    video.set(cv2.CAP_PROP_FRAME_WIDTH, 320)  # 宽度
    video.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)  # 高度
    video.set(10,4)

    # get_param()
    cnt=0
    now = time.time()
    last = time.time()
    fps=0.0
    while True:
        while video.isOpened():
            ret, frame = video.read()
            cnt+=1
            if cnt % 10 == 0:
                cnt=0
                last = now
                now = time.time()
                fps = 10/(now-last)
            if ret is True:
                cv2.imshow('video', frame)
                print("帧率：{:4.1f}  图像宽高:{}×{}".format(fps,video.get(3),video.get(4)))
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
            else:
                break
        print("can't open")
