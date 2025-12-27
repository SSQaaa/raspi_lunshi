import cv2
import time

if __name__ == '__main__':
    cap = cv2.VideoCapture(0)
    cap.set(6,cv2.VideoWriter.fourcc('M','J','P','G'))
    cap.set(3,1280)
    cap.set(4,720)
    # cap.set(3,640)
    # cap.set(4,480)
    # cap.set(3,320)
    # cap.set(4,240)
    fps = cap.get(5)
    while True:
        starttime = time.time()
        ret, frame = cap.read()
        if ret:
            # frame = cv2.rotate(frame, cv2.ROTATE_180)        
            cv2.imshow("img", frame)
            print("fps:{:.1f}  true_fps:{:.1f}  shape:{:4d}x{:4d}    time:{:.1f}".format(cap.get(5), fps, frame.shape[1], frame.shape[0], time.time()))   # 获取帧率和图像尺寸并打印
        endtime = time.time()
        fps = 1/(endtime-starttime)
        if cv2.waitKey(1) & 0xff == ord('q'):
            break
    cap.release()
    cv2.destroyAllWindows()

