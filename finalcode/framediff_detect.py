import cv2

# @Function name:高斯滤波
# @Parameter    :
# img   原图
# @Return       :高斯滤波后的图
def gauss(img):
    return cv2.GaussianBlur(img,(11, 11),0)

# @Function name:识别敌人
# @Parameter    :
# last_frame    上一帧
# now_frame     这一帧
# openshow      是否开启图像显示
def detect_enemy(last_frame, now_frame, openshow=0):
    while True:
        structure1 = cv2.getStructuringElement(0, (3, 3))   # 矩形结构元素
        structure2 = cv2.getStructuringElement(1, (3, 3))   # 十字结构元素
        img1=gauss(last_frame)  # 高斯滤波
        img2=gauss(now_frame)   # 高斯滤波
        diff=cv2.absdiff(img1,img2)# 获得两帧之间的差异
        
        gray=cv2.cvtColor(diff,cv2.COLOR_BGR2GRAY)  # 灰度
        blur=gauss(gray) # 高斯滤波
        _,th=cv2.threshold(blur,20,255,cv2.THRESH_BINARY)    # 二值化
        eroded = cv2.erode(th, None, iterations=3)  # 腐蚀
        dilated=cv2.dilate(eroded,None,iterations=3)    # 膨胀
        contours,_=cv2.findContours(dilated,cv2.RETR_TREE,
                                    cv2.CHAIN_APPROX_SIMPLE)    # 找框
        for contour in contours:
            (x, y, w, h) = cv2.boundingRect(contour)
            if cv2.contourArea(contour) < 1000:
                continue
            else:
                if openshow==1:
                    cv2.rectangle(img1, (x, y), (x + w, y + h), (0, 255, 0), 5)
        if openshow==1:
            cv2.imshow('diff',diff) # 显示两帧之间的差异
            cv2.imshow('th', th)  # 显示二值
            cv2.imshow('eroded', eroded)  # 显示腐蚀后二值图
            cv2.imshow('dilated',dilated)    # 显示膨胀后二值图
            cv2.imshow('image',img1)    # 显示框选图
        if cv2.waitKey(1) & 0xff == ord('q'):
            break
    cv2.destroyAllWindows()
