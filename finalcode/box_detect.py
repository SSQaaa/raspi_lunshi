import os
import cv2 as cv
import numpy as np
import math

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

    # 黄色/MPEG格式
    # lower_blue = np.array([15, 43, 46])
    # upper_blue = np.array([34, 225, 220])
    # 绿色/YUY2格式
    lower_blue = np.array([34, 43, 46])
    upper_blue = np.array([77, 255, 255])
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

def box_detect_once(frame, open_imshow):
    rows = frame.shape[0]
    cols = frame.shape[1]
    # print(rows, cols)

    delta_x = 9999
    delta_y = 9999

    left_bottom = [0, 0.2*rows]
    right_bottom = [0, 0.9*rows]
    apex = [cols,0.9*rows]
    arf = [cols,0.2*rows]
    vertices = np.array([left_bottom, right_bottom, apex, arf], np.int32)


    imagnew = roi_mask(frame, vertices)
    imag1 = getcolor(imagnew)
    kernel = np.ones((3,3), np.uint8)
    dilate1imag = cv.dilate(imag1, kernel)
    if open_imshow == 1:
        cv.imshow('im',dilate1imag)
    contours, _ = cv.findContours(dilate1imag, cv.RETR_TREE, cv.CHAIN_APPROX_SIMPLE)
    n = len(contours)  # 轮廓的个数
    cv_contours = []
    maxarea=0
    maxx=0
    for contour in contours:
        area = cv.contourArea(contour)
        perimeter = cv.arcLength(contour, True)  # 计算轮廓周长
        approx = cv.approxPolyDP(contour, 0.02 * perimeter, True)  # 获取轮廓角点坐标
        CornerNum = len(approx)  # 轮廓角点的数量
        x, y, w, h = cv.boundingRect(approx)  # 获取坐标值和宽度、高度
        
        # if  area <=4000 and area >=200 and abs(w-h)<5 and CornerNum<=8:
        if  area <=4000 and area >=150 and abs(w-h)<5 and CornerNum<=7:
            if area>maxarea:
                maxarea=area
                maxx=x
                # xy = "(%d,%d)" % (x, y)
                # delta_x = x-cols/2
                # delta_y = rows/2-y
                # if open_imshow == 1:
                #     cv.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)  # 绘制边界框
                #     cv.putText(frame, xy, (x + (w // 2), y + (h // 2)), cv.FONT_HERSHEY_COMPLEX, 0.6, (0, 0, 0),
                #                 1)  # 绘制文字
                # break
        else:
            cv_contours.append(contour)
    for contour in contours:
        area = cv.contourArea(contour)
        perimeter = cv.arcLength(contour, True)  # 计算轮廓周长
        approx = cv.approxPolyDP(contour, 0.02 * perimeter, True)  # 获取轮廓角点坐标
        CornerNum = len(approx)  # 轮廓角点的数量
        x, y, w, h = cv.boundingRect(approx)  # 获取坐标值和宽度、高度
        if area==maxarea and maxx==x:
            xy = "(%d,%d)" % (x, y)
            delta_x = x-cols/2
            delta_y = rows/2-y
            if open_imshow == 1:
                cv.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)  # 绘制边界框
                cv.putText(frame, xy, (x + (w // 2), y + (h // 2)), cv.FONT_HERSHEY_COMPLEX, 0.6, (0, 0, 0),
                                1)  # 绘制文字
            break
    if open_imshow == 1:
        cv.imshow('imag2',frame)
        cv.fillPoly(dilate1imag, cv_contours, (0, 0, 0))
        cv.imshow('imag1', dilate1imag)
    cv.waitKey(1)
    return delta_x, delta_y

if __name__ == '__main__':
    cap = cv.VideoCapture(0)
    # cap.set(6,cv.VideoWriter.fourcc('M','J','P','G'))
    cap.set(3,320)
    cap.set(4,240)
   

    try:
        while cap.isOpened():
            ret, img = cap.read()
            # print(ret)
            if ret:
                box_delta_x, box_delta_y = box_detect_once(img, 1)
                print("x={} y={}".format(box_delta_x, box_delta_y))
    except BaseException as e:
        if isinstance(e, KeyboardInterrupt):
            cap.release()
            cv.destroyAllWindows()
            print("手动终止，释放成功！")
        else:
            print(e)
    cap.release()
    cv.destroyAllWindows()
    print("运行完成，释放成功！")