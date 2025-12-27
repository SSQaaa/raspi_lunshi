import serial
from time import sleep

# @Function name:串口接收
# @Description	:只接收一次数据，不打印
# @Parameter	:
# serial	串口对象
# @Return		:接收到的数据
def receive(serial):
	while True:
		sleep(0.3)
		print("reading...")
		count = serial.inWaiting()
		get_data=''
		if count > 0:
			get_data = serial.read(count)
			get_data = get_data.decode('utf-8')
			return get_data
		else:
			continue


# @Function name:串口接收
# @Description	:循环接收数据并打印，可用于线程中
# @Parameter	:
# serial	串口对象
def receive_thread(serial):
	while True:
		data = receive(serial)
		print("send_data:{}".format(data))

# @Function name:串口发送utf8
# @Parameter
# serial	串口对象
# send_data	要发送的数据
def sendutf8(serial,send_data):
	serial.write(send_data.encode('utf-8'))

# @Function name:串口发送十六进制
# @Parameter
# serial	串口对象
# hexStr	要发送的十六进制字符串如"0010020113"即为"0x00 0x10 0x02 0x01 0x13"
def sendhex(serial,hexStr):
	bytes_hex = bytes.fromhex(hexStr)	# 格式化
	serial.write(bytes_hex)

	# Alternative method
	# serial.write(bytearray(bytes_hex))



if __name__ == '__main__':
	ser = serial.Serial('/dev/ttyUSB0', 115200, timeout=0.5)
	data="nb"
	sendutf8(ser, data)
	receive_thread(ser)
