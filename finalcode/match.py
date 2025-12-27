#!/bin/python
# -*- coding: UTF-8 -*-
import threading
from up_controller import UpController
import time
import cv2
import apriltag
import numpy as np
import uptech
import serial
import myserial
from pid import PID
# import box_detect_copy as box_detect
import box_detect

# CHECK LIST
# 挥手启动已开
# 首次上台已开
# 挥手传感器没遮挡
# 对正传感器没歪
# 摄像头测试
# 电机驱动已通电

# 偏差量均为左负右正，上正下负

# 用词：方块==能量块==apriltag==二维码

# =======================Update=============================
# 202208072326  无目标时串口只发送两次信息
# 202208080121  另开线程读取摄像头信息；可一键选择是否开启图片显示和帧率计算；帧率提升4-12帧
# 202208081720  读取和识别线程顺序优化，防止识别线程读不到图；只输出最大面积的apriltag坐标；优化无目标发送有限次信息的判断逻辑；两次释放摄像头；main函数放置到类中
# 202208082325  增加帧差分法敌人识别；增加ROI错误设置判断；增加敌人标识flag=4；apriltag识别和敌人识别分别显示可选标识符
# 202208090016  可选择串口发送规则（敌人识别和方块识别发送的优先级）
# 202208091925  可选择是否识别敌人；测试ok
# 202208102204  增加方块识别（串口发送逻辑未加）
# 202208110013  增加方块识别的串口发送逻辑，优先级：不可推方块>可推方块>障碍块>敌人；
# 202208112215  修复障碍块优先级bug；障碍块flag与方块flag一致
# 202208122213  使用YUY2格式读取；使用绿色方块；（可能）更改串口发送频次；优化debug打印内容；删除串口发送规则选择
# 202208131840  决赛视频
# 20220817xxxx  import box_detect_copy as box_detect可加入识别绿色敌人，直接import box_detect为识别障碍块
# =======================Update=============================


# ==========================模式和参数设置=====================
open_imshow_flag    =   0   # 是否开启apriltag识别图片显示，比赛时关闭！
open_showenemy_flag =   0   # 是否开启敌人识别图片显示，比赛时关闭！
open_showbox_flag   =   1   # 是否开启障碍物识别图片显示，比赛时关闭！
open_timecalc_flag  =   1   # 是否开启帧率和程序运行时间计算，比赛时关闭！


open_enemy_detect   =   0   # 是否开启敌人识别

# 选择串口发送规则
# 关闭敌人检测时任选一种发送规则均可
# 分两个flag的前置条件：推敌人为一直推到擂台边缘为止，推方块为跟踪推
# 1：推敌人和推方块为同一个标识符flag=1（这种情况不能使用帧差分法识别敌人，需要确保在自己车动时也能实时跟踪敌人；控制车运动时无需区分两种目标）
# 2：推敌人flag=4，推方块flag=1；同时出现敌人和方块时，发送距离近的目标（这种情况中不能使用帧差分法识别敌人，需要确保在自己车动时不会误识别到敌人，否则会导致车在动时无法识别方块）
# 3：推敌人flag=4，推方块flag=1，推障碍物flag=5；优先级：不可推方块>可推方块>障碍块>敌人；
choose_send_flag = 2

KP = 1
KI = 0.1
KD = 0

# ==========================模式和参数设置=====================


# ==========================id设置和规则选择===========================

# 规则1：蓝方能量块id=1，黄方能量块id=2，中立能量块id=0；需要推对方能量块和中立能量块，不可以推己方能量块
my_name     =   1   # 我方颜色：1为蓝色，2为黄色
blue_id     =   1   # 蓝方能量块id
yellow_id   =   2   # 黄方能量块id
middle_id   =   0   # 中立能量块id

# 规则2：能量块id=1，炸弹id=0；需要推能量块，不可以推炸弹
energy_id   =   1   # 能量块id
boom_id     =   0   # 炸弹id

# 规则选择，1为规则1，2为规则2
choose_rule =   2
# ==========================id设置和规则选择===========================


# ==================摄像头参数设置==========================
# 图像宽高
# w = 1280
# h = 720
# w = 640
# h = 480
w = 320
h = 240
# ==================摄像头参数设置==========================


# ==================AprilTag识别参数设置==========================
# ROI边界
# ROI_left = w/2-w/4
# ROI_right = w/2+w/4
ROI_left = 20
ROI_right = w-20
# ==================AprilTag识别参数设置==========================


# ==================敌人识别参数设置===============================
ROI_left_enemy = w*0.1
ROI_right_enemy = w*0.9
ROI_top_enemy = h*0.1
ROI_bottom_enemy = h*0.9

# ==================敌人识别参数设置===============================


# ==================初始化==不可更改==============================
# ------------------AprilTag_id预处理------------------------
not_id = []     # 不可以推的AprilTag的id
target_id = []  # 目标AprilTag的id（要推的id）
if choose_rule == 1:
    if my_name == 1:    # 我方为蓝色
        not_id = [blue_id]   
        target_id = [yellow_id, middle_id]
    elif my_name == 2:  # 我方为黄色
        not_id = [yellow_id]
        target_id = [blue_id, middle_id]
    else:
        print("Error:队伍颜色设置错误")
        exit()
elif choose_rule == 2:
    not_id = [boom_id]
    target_id = [energy_id]
else:
    print("Error:规则选择设置错误")
    exit()
# ------------------AprilTag_id预处理------------------------
# ------------------参数检查---------------------------------
if ROI_right-ROI_left<=0 or ROI_right_enemy-ROI_left_enemy<=0 or ROI_bottom_enemy-ROI_top_enemy<=0:
    print("Error:ROI参数设置错误")
    exit()
# ------------------参数检查---------------------------------
# ==================初始化==不可更改==============================


class Match:
    
    def __init__(self):
        self.cap = cv2.VideoCapture(0)   # 初始化摄像头
        # self.cap.set(6,cv2.VideoWriter.fourcc('M','J','P','G'))
        self.cap.set(3,w)
        self.cap.set(4,h)

        self.get_frame_thread_start = 0
        
        get_frame = threading.Thread(target = self.get_frame_thread)    # 建立获取图像线程
        get_frame.setDaemon(True)
        get_frame.start()

        self.timedelay = 0.0    # 程序用时
        self.fps = 0.0  # apriltag处理帧率
        if open_timecalc_flag == 1:
            self.total_frames = 0 # 程序运行开始的总帧数
            self.time_start = 0.0 # 程序运行的开始时间

        # apriltag识别器
        self.at_detector = apriltag.Detector(apriltag.DetectorOptions(  families='tag36h11',
                                                                        nthreads=4,         # default=4，线程数
                                                                        quad_decimate=1,  # default=1.0，在低分辨率图像上识别，节省空间，牺牲姿态精度和检出率
                                                                        )) 
        self.tag_id = -1    # 识别到的AprilTag_id
        self.tag_delta_x = 0.0    # AprilTag横轴偏差量
        self.tag_delta_y = 0.0    # AprilTag纵轴偏差量
        apriltag_detect = threading.Thread(target = self.apriltag_detect_thread)    # 建立识别AprilTag线程
        apriltag_detect.setDaemon(True)
        apriltag_detect.start()
        
        self.enemy_flag = 0     # 是否有敌人标识符，0无，1有
        self.enemy_delta_x = 0  # 敌人横轴偏差量
        self.enemy_delta_y = 0  # 敌人纵轴偏差量

        # 敌人识别器
        if open_enemy_detect ==1:
            enemy_detect = threading.Thread(target = self.enemy_detect_thread)    # 建立识别敌人线程
            enemy_detect.setDaemon(True)
            enemy_detect.start()

        self.box_flag = 0     # 是否有障碍物标识符，0无，1有
        self.box_delta_x = 0  # 敌人横轴偏差量
        self.box_delta_y = 0  # 敌人纵轴偏差量
        # 障碍物识别器
        box_detect = threading.Thread(target = self.box_detect_thread)    # 建立识别障碍物线程
        box_detect.setDaemon(True)
        box_detect.start()

        self.delta_x = 0    # 最后串口发送的偏差量
        self.delta_y = 0    # 最后串口发送的偏差量

        self.flag = 0   # 识别目标标识符，0初始，1有目标，2无目标，3不可推，4敌人
        self.no_target_flag = 0 # 标记串口上次是否已发送无目标的信号。如果已发送过，为1，如果上一次不是无目标，为0
        self.ser = serial.Serial('/dev/ttyUSB0', 115200, timeout=0.5)   # 初始化串口

        self.pid = PID(KP,KI,KD)
        self.controller = UpController()
        self.up = uptech.UpTech()
        self.version = "HDU NB"
        self.controller.lcd_display(self.version)


    # @Function name:读取摄像头图像
    # @Description  :读取到的图片存储在全局变量frame中
    def get_frame_thread(self):
        print("get_frame start")

        ret, img = self.cap.read()  # 首次读取
        while not ret:  # 等待摄像头开启
            if not self.cap.isOpened():
                self.cap.open(0)
            ret, img = self.cap.read()
        self.frame = img     # 供识别线程读取
        self.last_frame = img
        self.get_frame_thread_start = 1

        print("图像读取成功！")
        while True:
            try:
                ret, img = self.cap.read()
                if ret:
                    self.last_frame = self.frame
                    self.frame = img     # 供识别线程读取
            except Exception as e:
                print(e)
        

    # @Function name:识别apriltag
    # @Description  :识别到的id存储在self.tag_id中，如果没有识别到，self.tag_id=-1
    def apriltag_detect_thread(self):
        print("detect start")
        # 等待图像读取成功
        while self.get_frame_thread_start == 0:
            time.sleep(0.01)
        while True:
            if open_timecalc_flag == 1:
                start = time.time()
                if self.total_frames == 0:
                    self.time_start = time.time()
            try:
                if open_imshow_flag == 1:
                    img = self.frame.copy()  # 这里必须深拷贝，否则会被读取图片的线程直接覆盖掉
                    cv2.line(img, ((int)(ROI_left),0),((int)(ROI_left),h),(255,0,0),5)
                    cv2.line(img, ((int)(ROI_right),0),((int)(ROI_right),h),(255,0,0),5)
                frameROI = self.frame[0:h,(int)(ROI_left):(int)(ROI_right)]    # 设置ROI
                grayROI = cv2.cvtColor(frameROI, cv2.COLOR_BGR2GRAY)
                tags = self.at_detector.detect(grayROI)
                self.tag_id=-1
                center_x = (int)(w/2-ROI_left)  # 初始化为ROI裁剪后的图片中心位置的横坐标
                center_y = (int)(h/2)   # 初始化为ROI裁剪后的图片中心位置的纵坐标
                self.tag_delta_x = 0
                self.tag_delta_y = 0
                
                # 计算最大面积的tag，存储在maxtag中
                if tags:
                    maxtag = tags[0]
                    maxarea = 0.0
                    for tag in tags:
                        nowarea = self.area(tuple(tag.corners[0].astype(int)), tuple(tag.corners[1].astype(int)), tuple(tag.corners[2].astype(int)), tuple(tag.corners[3].astype(int)))
                        if open_imshow_flag == 1:
                            img = cv2.putText(img, str(nowarea), tuple(tag.center.astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
                        if nowarea > maxarea:
                            maxarea = nowarea
                            maxtag = tag

                    self.tag_id = maxtag.tag_id    # 赋值tagid
                    # 获取目标中心在原图中的坐标
                    center_x = tuple(maxtag.center.astype(int))[0]
                    center_y = tuple(maxtag.center.astype(int))[1]
                    self.tag_delta_x = center_x-(int)(w/2-ROI_left)
                    self.tag_delta_y = (int)(h/2)-center_y
                    if open_imshow_flag == 1:
                        # 图片输出字圈线
                        img = cv2.putText(img, "tag_delta_x:{}".format(self.tag_delta_x), (5, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)       
                        img = cv2.putText(img, "center_x:{}".format(center_x), (5, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
                        img = cv2.putText(img, "ROI_left:{}".format(ROI_left), (5, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
                        cv2.circle(img, (center_x+(int)(ROI_left),center_y), 4, (0, 255, 0), 2) # center
                        cv2.circle(img, (tuple(maxtag.corners[0].astype(int))[0]+(int)(ROI_left),tuple(maxtag.corners[0].astype(int))[1]), 4, (255, 0, 0), 2) # left-top
                        cv2.circle(img, (tuple(maxtag.corners[1].astype(int))[0]+(int)(ROI_left),tuple(maxtag.corners[1].astype(int))[1]), 4, (255, 0, 0), 2) # right-top
                        cv2.circle(img, (tuple(maxtag.corners[2].astype(int))[0]+(int)(ROI_left),tuple(maxtag.corners[2].astype(int))[1]), 4, (255, 0, 0), 2) # right-bottom
                        cv2.circle(img, (tuple(maxtag.corners[3].astype(int))[0]+(int)(ROI_left),tuple(maxtag.corners[3].astype(int))[1]), 4, (255, 0, 0), 2) # left-bottom
                if open_imshow_flag == 1:
                    cv2.imshow("img", img)
            except Exception as e:
                print(e)
            
            if open_timecalc_flag == 1:
                end = time.time()
                self.fps = 1/(end-start)
                self.timedelay = end-start
                self.total_frames += 1

            if open_imshow_flag == 1:
                if cv2.waitKey(1) & 0xff == ord('q'):
                    break

    # @Function name:识别敌人
    # @Description  :是否有敌人标识符为self.enemy_flag；敌人位置偏量为self.enemy_delta_x和self.enemy_delta_y
    def enemy_detect_thread(self):
        print("enemy detect start")
        # 等待图像读取成功
        while self.get_frame_thread_start == 0:
            time.sleep(0.01)
        while True:
            try:
                structure1 = cv2.getStructuringElement(0, (3, 3))   # 矩形结构元素
                structure2 = cv2.getStructuringElement(1, (3, 3))   # 十字结构元素
                if open_showenemy_flag==1:
                    image=self.last_frame.copy()
                img1=self.gauss(self.last_frame[int(ROI_top_enemy):int(ROI_bottom_enemy), (int)(ROI_left_enemy):(int)(ROI_right_enemy)])  # 设置ROI和高斯滤波
                img2=self.gauss(self.frame[int(ROI_top_enemy):int(ROI_bottom_enemy), (int)(ROI_left_enemy):(int)(ROI_right_enemy)])   # 高斯滤波
                diff=cv2.absdiff(img1,img2)# 获得两帧之间的差异
                gray=cv2.cvtColor(diff,cv2.COLOR_BGR2GRAY)  # 灰度
                blur=self.gauss(gray) # 高斯滤波
                _,th=cv2.threshold(blur,20,255,cv2.THRESH_BINARY)    # 二值化
                eroded = cv2.erode(th, None, iterations=3)  # 腐蚀
                dilated=cv2.dilate(eroded,None,iterations=3)    # 膨胀
                contours,_=cv2.findContours(dilated,cv2.RETR_TREE,
                                            cv2.CHAIN_APPROX_SIMPLE)    # 找框
                maxarea = 0
                maxenemy = (0,0,0,0)
                for contour in contours:
                    (x, y, width, height) = cv2.boundingRect(contour)
                    area = cv2.contourArea(contour)
                    if area < 1000:
                        continue
                    else:
                        if area > maxarea:
                            maxarea = area
                            maxenemy = (x, y, width, height)
                (x, y, width, height) = maxenemy
                if width != 0:  # 如果有目标
                    self.enemy_flag = 1
                    self.enemy_delta_x = (int)(x+width/2-(w/2-ROI_left_enemy))
                    self.enemy_delta_y = (int)(h/2-ROI_top_enemy-(y+height))
                else:   # 没有目标，变量初始化
                    self.enemy_flag = 0
                    self.enemy_delta_x = 0
                    self.enemy_delta_y = 0
                if open_showenemy_flag==1:
                    if width != 0:
                        cv2.rectangle(image, (x+(int)(ROI_left_enemy), y+(int)(ROI_top_enemy)), (x + width+(int)(ROI_left_enemy), y + height+(int)(ROI_top_enemy)), (0, 255, 0), 5)
                    # cv2.imshow('diff',diff) # 显示两帧之间的差异
                    # cv2.imshow('th', th)  # 显示二值
                    # cv2.imshow('eroded', eroded)  # 显示腐蚀后二值图
                    cv2.imshow('dilated',dilated)    # 显示膨胀后二值图
                    image = cv2.putText(image, "delta_x:{}".format(self.enemy_delta_x), (int(ROI_left_enemy), int(ROI_top_enemy+20)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                    image = cv2.putText(image, "delta_y:{}".format(self.enemy_delta_y), (int(ROI_left_enemy), int(ROI_top_enemy+40)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                    cv2.line(image, ((int)(ROI_left_enemy),0),((int)(ROI_left_enemy),h),(255,0,0),5)
                    cv2.line(image, ((int)(ROI_right_enemy),0),((int)(ROI_right_enemy),h),(255,0,0),5)
                    cv2.line(image, (0,(int)(ROI_top_enemy)),(w,(int)(ROI_top_enemy)),(255,0,0),5)
                    cv2.line(image, (0,(int)(ROI_bottom_enemy)),(w,(int)(ROI_bottom_enemy)),(255,0,0),5)
                    cv2.imshow('image_enemy',image)    # 显示框选图
                if cv2.waitKey(1) & 0xff == ord('q'):
                    break
            except Exception as e:
                print(e)
        cv2.destroyAllWindows()

    # @Function name:识别障碍物
    # @Description  :是否有障碍物标识符为self.box_flag；敌人位置偏量为self.box_delta_x和self.box_delta_y
    def box_detect_thread(self):
        print("box detect start")
        # 等待图像读取成功
        while self.get_frame_thread_start == 0:
            time.sleep(0.01)
        while True:
            try:
                self.box_delta_x, self.box_delta_y = box_detect.box_detect_once(self.frame, open_showbox_flag)
                if self.box_delta_x == 9999 and self.box_delta_y == 9999:
                    self.box_flag = 0   # 无障碍块
                else:
                    self.box_flag = 1   # 有障碍块
            except Exception as e:
                print(e)
    # @Function name:高斯滤波
    # @Parameter    :
    # img   原图
    # @Return       :高斯滤波后的图
    def gauss(self, img):
        return cv2.GaussianBlur(img,(11, 11),0)


    # @Function name:计算四边形面积
    # @Description  :四点为顺时针顺序（按照笛卡尔坐标系）
    # @Parameter    :
    # p1    点1的元组，(x,y)
    # p2    点2的元组，(x,y)
    # p3    点3的元组，(x,y)
    # p4    点4的元组，(x,y)
    # @Return       :返回面积
    def area(self, p1, p2, p3, p4):
        s1 = 0.5*(p1[0]*p2[1]+p2[0]*p3[1]+p3[0]*p1[1]-p1[0]*p3[1]-p2[0]*p1[1]-p3[0]*p2[1])  # 向量叉乘计算三角形面积
        s2 = 0.5*(p1[0]*p3[1]+p3[0]*p4[1]+p4[0]*p1[1]-p1[0]*p4[1]-p3[0]*p1[1]-p4[0]*p3[1])  # 向量叉乘计算三角形面积
        return s1+s2


    # @Function name:判断是否要发送AprilTag坐标
    # @Return       :返回(x偏差量坐标，y偏差量坐标，flag值)
    def judge_tag(self):
        flag = 0
        if self.tag_id == -1:  # 没有目标
            flag = 2
            return 0, 0, flag
        else:
            for id in not_id:
                if self.tag_id == id:  # 不可推
                    flag = 3
                    return 0, 0, flag
            for id in target_id:
                if self.tag_id == id:  # 需要推
                    flag = 1
                    return self.tag_delta_x, self.tag_delta_y, flag
        return 0, 0, 0

    # @Function name:综合赋值串口需要发送的坐标
    def judge_send(self):
        # 推敌人flag=4，推方块flag=1，推障碍物flag=5；优先级：不可推方块>可推方块>障碍块>敌人
        tag_x, tag_y, flag = self.judge_tag()
        if self.enemy_flag == 0: # 如果没有敌人
            if flag == 3: # 有不可推的方块，直接发送
                self.delta_x = tag_x
                self.delta_y = tag_y
                self.flag = 3
            elif flag == 1:   # 有方块，pid计算后发送
                self.delta_x = self.pid.calc(tag_x)
                self.delta_y = tag_y
                self.flag = 1
            elif self.box_flag == 1:    # 有障碍块，直接发送
                self.delta_x = self.box_delta_x
                self.delta_y = self.box_delta_y
                self.flag = 5            # ////////////////////////////////////////////////////////原5
            else:   # 没有目标
                self.delta_x = 0
                self.delta_y = 0
                self.flag = 2
        elif self.enemy_flag == 1:  # 有敌人，判断y轴较近的坐标发送，y轴一样近则按照优先级发送
            if flag == 3:   # 不可推，优先发送不可推标识符
                self.delta_x = tag_x
                self.delta_y = tag_y
                self.flag = 3
            elif flag == 2 and self.box_flag == 0: # 没有方块并且没有障碍块，pid计算后发送敌人坐标
                self.delta_x = self.pid.calc(self.enemy_delta_x)
                self.delta_y = self.enemy_delta_y
                self.flag = 4
            elif flag == 1: # 有Apriltag，判断远近、计算pid后发送较近的坐标
                if tag_y-self.enemy_delta_y>0:  # 敌人较近
                    self.delta_x = self.pid.calc(self.enemy_delta_x)
                    self.delta_y = self.enemy_delta_y
                    self.flag = 4
                else:  # AprilTag较近或一样近
                    self.delta_x = self.pid.calc(tag_x)
                    self.delta_y = tag_y
                    self.flag = 1
            elif self.box_flag == 0: # 有障碍块，判断远近、计算pid后发送较近的坐标
                if self.box_delta_y - self.enemy_delta_y > 0:  # 敌人较近，PID计算后发送敌人坐标
                    self.delta_x = self.pid.calc(self.enemy_delta_x)
                    self.delta_y = self.enemy_delta_y
                    self.flag = 4
                else:  # 障碍块较近或一样近，直接发送障碍块坐标
                    self.delta_x = self.box_delta_x
                    self.delta_y = self.box_delta_y
                    self.flag = 5                      # /////////////////////////////////////////原5
        if self.flag != 2:  # 如果这次是有目标的，正常发送
            self.send(self.delta_x, self.delta_y, self.flag)
            self.no_target_flag = 0 # 标记本次为有目标
        elif self.flag == 2:  # 如果这次无目标
            if self.no_target_flag >= 3: # 如果已经连续三次是无目标
                pass
            else:
                self.send(self.delta_x, self.delta_y, self.flag)
                self.no_target_flag += 1 # 无目标计数+1
            
    # @Function name:串口格式化数据并发送数据
    # @Parameter    :
    # x     目标坐标x，左负右正
    # y     目标坐标y，上正下负
    def send(self, x, y, flag):
        data = "&x="+str(int(x))+"&y="+str(int(y))+"&type="+str(flag)+"&\r\n"
        myserial.sendhex(self.ser, "AABB")
        myserial.sendutf8(self.ser, data)

    # @Function name:主函数
    # @Description  :方便简化main中的内容
    def main(self):
        while True:
            time.sleep(0.05)
            self.judge_send()  # 判断并发送
            print("串口flag={} x={:4d} y={:4d} fps={:2.1f} tag_id={:2d} 障碍flag={} 敌人flag={}".format(self.flag, int(self.delta_x), int(self.delta_y), self.fps, self.tag_id, self.box_flag, self.enemy_flag))
        # while True:
        #     time.sleep(0.01)
        #     myserial.sendutf8(self.ser, 'abaabaaba')

if __name__ == '__main__':
    match = Match()
    try:
        match.main()
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            match.cap.release()
            cv2.destroyAllWindows()
            print("手动终止，释放成功！")
            if open_timecalc_flag == 1:
                all_time = time.time()-match.time_start
                all_fps = match.total_frames/all_time
                print("运行总时间：{:.2f}s  处理总帧数：{}  平均fps：{:.2f}".format(all_time, match.total_frames, all_fps))
        else:
            print(e)
    match.cap.release()
    cv2.destroyAllWindows()
    print("运行完成，释放成功！")