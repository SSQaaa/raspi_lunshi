import cv2
import threading
from up_controller import UpController
import apriltag

class match:
    def __init__(self):
        self.controller = UpController()
        self.tag_id = -1
        self.delta_x = 0
        self.delta_y = 0

        self.at_detector = apriltag.Detector(apriltag.DetectorOptions(families='tag36h11 tag25h9'))
        apriltag_detect = threading.Thread(target = self.apriltag_detect)
        apriltag_detect.setDaemon(True)
        apriltag_detect.start()

    def apriltag_detect(self):
        print("detect start")
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

        w = 640
        h = 480
        ROI_left = w/2-w/3
        ROI_right = w/2+w/3
        cap.set(3,w)
        cap.set(4,h)

        while True:
            ret, frame = cap.read()
            if ret:
                img = frame.copy()
                cv2.line(img, ((int)(ROI_left),0),((int)(ROI_left),h),(255,0,0),5)
                cv2.line(img, ((int)(ROI_right),0),((int)(ROI_right),h),(255,0,0),5)
                frame = frame[0:h,(int)(ROI_left):(int)(ROI_right)]    # 设置ROI
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                tags = self.at_detector.detect(gray)
                self.tag_id=-1   # self
                center_x = (int)((w-2*ROI_left)/2)# self
                center_y = (int)(h/2)# self
                self.delta_x = 0# self
                self.delta_y = 0# self

                for tag in tags:
                    self.tag_id = tag.tag_id# self
                    center_x = (int)((tuple(tag.corners[0].astype(int))[0]+tuple(tag.corners[1].astype(int))[0]+tuple(tag.corners[2].astype(int))[0]+tuple(tag.corners[3].astype(int))[0])/4)# self
                    center_y = (int)((tuple(tag.corners[0].astype(int))[1]+tuple(tag.corners[1].astype(int))[1]+tuple(tag.corners[2].astype(int))[1]+tuple(tag.corners[3].astype(int))[1])/4)# self
                    self.delta_x = center_x-(int)((w-2*ROI_left)/2)
                    self.delta_y = (int)(h/2)-center_y
                    print("tag_id = {}  x:{} y:{} delta_x:{} delta_y:{}".format(self.tag_id,center_x,center_y,self.delta_x,self.delta_y))# self
                    cv2.circle(img, (center_x+(int)(ROI_left),center_y), 4, (0, 255, 0), 2) # center    # self
                    cv2.circle(img, (tuple(tag.corners[0].astype(int))[0]+(int)(ROI_left),tuple(tag.corners[0].astype(int))[1]), 4, (255, 0, 0), 2) # left-top
                    cv2.circle(img, (tuple(tag.corners[1].astype(int))[0]+(int)(ROI_left),tuple(tag.corners[1].astype(int))[1]), 4, (255, 0, 0), 2) # right-top
                    cv2.circle(img, (tuple(tag.corners[2].astype(int))[0]+(int)(ROI_left),tuple(tag.corners[2].astype(int))[1]), 4, (255, 0, 0), 2) # right-bottom
                    cv2.circle(img, (tuple(tag.corners[3].astype(int))[0]+(int)(ROI_left),tuple(tag.corners[3].astype(int))[1]), 4, (255, 0, 0), 2) # left-bottom
                    cv2.imshow("img", img)
            # except Exception as e:
            #     print(e)
            #     pass    
            
            # if cv2.waitKey(100) & 0xff == ord('q'):
            #     break
            if cv2.waitKey(1) & 0xff == ord('q'):
                break
        cap.release()
        cv2.destroyAllWindows()
    
    def edge(self):
        left_front = self.controller.io_data[0]
        # 右前红外光电传感器
        right_front = self.controller.io_data[1]
        # 右后红外光电传感器
        right_back = self.controller.io_data[2]
        # 左后红外光电传感器
        left_back = self.controller.io_data[3]
        return left_front+right_front+right_back+left_back

if __name__ == '__main__':
    matchdemo = match()
    
    
    while 1:
        print(matchdemo.tag_id)
        matchdemo.apriltag_detect()
        # # 跟踪
        # if matchdemo.tag_id!=-1:
        #     matchdemo.controller.move_cmd(600,600)
        #     while 1:
        #         if abs(matchdemo.delta_x) > 50:
        #             target_left_speed = 1000 if 600+matchdemo.delta_x > 1000 else 600+matchdemo.delta_x
        #             target_left_speed = 1000 if 600-matchdemo.delta_x > 1000 else 600-matchdemo.delta_x
        #             matchdemo.controller.move_cmd(600+matchdemo.delta_x,600-matchdemo.delta_x)
        #         else:
        #             matchdemo.controller.move_cmd(600,600)
        #         if matchdemo.edge()!=0:
        #             matchdemo.controller.move_cmd(0,0)
        #             break
        #         if matchdemo.tag_id==-1:
        #             matchdemo.controller.move_cmd(0,0)
        #             break