import cv2
import numpy as np


class BarCropping:
    def __init__(self, image):
        self.image = image
        self.height, self.width = self.image.shape[:2]
        self.gray = cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY)
        
    def enhance_region(self, region):
        """
        增强文本区域的对比度和清晰度
        """
        blurred = cv2.GaussianBlur(region, (5, 5), 0)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        enhanced = clahe.apply(blurred)
        return enhanced
    
    def detect_top_region(self, region):
        """
        仅检测状态栏特有的文本元素
        """
        enhanced = self.enhance_region(region)
        threshold_methods = []
    
        # OTSU阈值（黑色文本）
        _, otsu = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        threshold_methods.append(otsu)
        
        # OTSU反向阈值（白色文本）
        _, otsu_inv = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        threshold_methods.append(otsu_inv)
        
        # 自适应阈值
        adaptive = cv2.adaptiveThreshold(enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                       cv2.THRESH_BINARY, 11, 2)
        threshold_methods.append(adaptive)
        
        top_bar_texts = []
        for thresh_img in threshold_methods:
            # 消除小黑点
            kernel = np.ones((2,2), np.uint8)
            cleaned = cv2.morphologyEx(thresh_img, cv2.MORPH_OPEN, kernel)
            
            # 查找轮廓
            contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                x, y, w, h = cv2.boundingRect(contour)
                # 只检测状态栏特有的文本特征
                if self.is_bar_top(x, y, w, h, region.shape):
                    top_bar_texts.append((x, y, w, h))
        return top_bar_texts

    def is_bar_top(self, x, y, w, h, region_shape):
        """
        判断是否为顶部状态栏
        """
        # 宽度和高度检查
        if h < 10 or h > 35: 
            return False
        if w < 15 or w > 120:  
            return False
        
        # 垂直位置检查：应该在区域的上半部分
        if y > region_shape[0] * 0.6:
            return False
        return True
    
    def detect_precise_top(self):
        """
        精确检测状态栏高度，确保不包含导航栏
        """
        
        # 只检测顶部很小的区域
        max_status_bar_height = int(self.height * 0.08)  # 最大8%
        top_region = self.gray[:max_status_bar_height, :]
        
        # 检测状态栏文本
        status_text_boxes = self.detect_top_region(top_region)
        
        # 计算状态栏高度
        all_text_bottoms = [y + h for x, y, w, h in status_text_boxes]
        max_text_bottom = max(all_text_bottoms)
        
        # 最小padding，确保不延伸到导航栏
        min_padding = 2
        max_padding = 8
        
        # 基于文本高度的20%
        avg_text_height = np.mean([h for x, y, w, h in status_text_boxes])
        dynamic_padding = max(min_padding, min(max_padding, int(avg_text_height * 0.2)))
        status_bar_height = max_text_bottom + dynamic_padding
        
        # 安全检查：确保不超过合理范围
        max_reasonable_height = int(self.height * 0.12)  # 不超过屏幕高度的12%
        status_bar_height = min(status_bar_height, max_reasonable_height)
        return status_bar_height
    
    def segment_top_bar(self):
        height = self.detect_precise_top()
        return self.image[height::]