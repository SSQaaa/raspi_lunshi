import cv2

def mouse_callback(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:  # 鼠标左键按下
        h, s, v = hsv_image[y, x]
        print(f'点({x}, {y})的HSV值为：H={h}, S={s}, V={v}')

# 加载图片
image = cv2.imread(r"/home/pi/Desktop/green1.png")
# 转换为HSV格式
hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

# 创建窗口并设置鼠标回调
cv2.namedWindow('image')
cv2.setMouseCallback('image', mouse_callback)
cv2.imshow('image', image)
cv2.waitKey(0)
cv2.destroyAllWindows()