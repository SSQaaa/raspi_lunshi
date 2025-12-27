#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import uptech
import time

class UpController:
    def __init__(self):
        self.up = uptech.UpTech()
        self.up.LCD_Open(2)
        self.up.LCD_SetFont(self.up.FONT_16X26)

    def lcd_display(self, content):
        self.up.LCD_PutString(30, 0, content)
        self.up.LCD_Refresh()

    def get_version(self):
        return self.up.GetVersion()

if __name__ == '__main__':
    controller = UpController()
    version = controller.get_version()
    print(f"Version: {version}")
    controller.lcd_display(f"Version: {version}")
