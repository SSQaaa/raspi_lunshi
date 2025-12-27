import os
import cv2 as cv
import numpy as np
import math
import glob

def getline(frame, cThr=None):
    if cThr is None:
        cThr = [100, 100]
    imggray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    imgBlur = cv.GaussianBlur(imggray, (5, 5), 1)
    imag_canny = cv.Canny(imgBlur, 150, 250)

    return imag_canny



def getcolor(frame):
    hsv = cv.cvtColor(frame, cv.COLOR_BGR2HSV)
    lower_white = np.array([0, 0, 221])
    upper_white = np.array([180, 30, 255])

    lower_blue = np.array([6, 43, 46])
    upper_blue = np.array([30, 255, 255])
    mask1 = cv.inRange(hsv, lower_blue, upper_blue)
    mask2 = cv.inRange(hsv, lower_white, upper_white)
    mask = mask1
    return mask

def roi_mask(img, vertics):
    mask = np.zeros_like(img)
    if len(img.shape) > 2:
        channel_count = img.shape[2]
        mask_color = (255,) * channel_count
    else:
        mask_color = 255
    cv.fillConvexPoly(mask, vertics, mask_color)
    masked_img = cv.bitwise_and(img, mask)
    return masked_img


rootlist = 'D:\work'
# vc = cv.VideoCapture(rootlist + r'\video4.mov')  # 读入视频文件
vc = cv.VideoCapture(0)
vc.set(6,cv.VideoWriter.fourcc('M','J','P','G'))
vc.set(3,320)
vc.set(4,240)
fps = vc.get(cv.CAP_PROP_FPS)
frameCount = vc.get(cv.CAP_PROP_FRAME_COUNT)
n_frame = int(vc.get(cv.CAP_PROP_FRAME_COUNT))
success, frame = vc.read()
i = 0

while success:
    i = i + 1
    success, frame = vc.read()

    if success:
        timeF = 60


        rows = frame.shape[0]
        cols = frame.shape[1]
        print(rows, cols)

        left_bottom = [0, 0]
        right_bottom = [0, 0.9*rows]
        apex = [cols,0.9*rows]
        arf = [cols,0]
        vertices = np.array([left_bottom, right_bottom, apex, arf], np.int32)

        imagnew = roi_mask(frame, vertices)
        imag1 = getcolor(imagnew)

        kernel = np.ones((3, 3), np.uint8)
        dilate1imag = cv.dilate(imag1, kernel, iterations=1)
        cv.imshow('im',dilate1imag)
        contours, _ = cv.findContours(dilate1imag, cv.RETR_TREE, cv.CHAIN_APPROX_SIMPLE)
        n = len(contours)  # 轮廓的个数
        cv_contours = []
        for contour in contours:
            area = cv.contourArea(contour)
            perimeter = cv.arcLength(contour, True)  # 计算轮廓周长
            approx = cv.approxPolyDP(contour, 0.02 * perimeter, True)  # 获取轮廓角点坐标
            CornerNum = len(approx)  # 轮廓角点的数量
            x, y, w, h = cv.boundingRect(approx)  # 获取坐标值和宽度、高度

            if  area <=4000 and area >=200 and abs(w-h)<5 and CornerNum<=8:


                xy = "(%d,%d)" % (x, y)
                cv.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)  # 绘制边界框
                cv.putText(frame, xy, (x + (w // 2), y + (h // 2)), cv.FONT_HERSHEY_COMPLEX, 0.6, (0, 0, 0),
                           1)  # 绘制文字
                continue
            else:
                cv_contours.append(contour)

        cv.imshow('imag2',frame)
        cv.fillPoly(dilate1imag, cv_contours, (0, 0, 0))
        cv.imshow('imag1', dilate1imag)
        cv.waitKey(1)

vc.release()
cv.destroyAllWindows()
