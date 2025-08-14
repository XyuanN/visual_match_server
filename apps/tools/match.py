import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from tools.bar_crop import BarCropping
from math import ceil


class PixelMatch:
    def __init__(self, src_img_path, dst_img_path):
        src_img = cv2.imread(src_img_path)
        src_img2 = BarCropping(src_img).segment_top_bar()
        dst_img = cv2.imread(dst_img_path)
        self.dst_img = BarCropping(dst_img).segment_top_bar()
        self.src_img = cv2.resize(src_img2, (self.dst_img.shape[1], self.dst_img.shape[0]), interpolation=cv2.INTER_AREA)

    def detect_elements(self):
        gray = cv2.cvtColor(self.src_img, cv2.COLOR_BGR2GRAY)
        width, height = gray.shape[:2]
        # 边缘检测
        edges = cv2.Canny(gray, 30, 100)
        
        # 形态学操作连接断开的边缘
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        
        # 寻找轮廓
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # 过滤有效轮廓
        ui_components = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if 300 <= area <= width * height * 0.5: 
                x, y, w, h = cv2.boundingRect(contour)
                aspect_ratio = w / h
                if 0.1 <= aspect_ratio <= 15: 
                    ui_components.append(contour)
        total_contours = len(ui_components)
        return total_contours

    def locate_diff(self):
        src_img = cv2.GaussianBlur(self.src_img, [5, 5], 0)
        dst_img = cv2.GaussianBlur(self.dst_img, [5, 5], 0)

        # 获取两个图像在对应像素位置上的差异值
        diff = cv2.absdiff(src_img, dst_img)
        # 转换为灰度图
        gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)

        # 应用阈值化，得到二值图像
        _, result = cv2.threshold(gray, 50, 255, cv2.THRESH_BINARY)

        # 对二值图像进行膨胀，突出差异区域
        result = cv2.dilate(result, np.ones([5, 5]))

        # 寻找差异区域的轮廓
        contours, _ = cv2.findContours(result, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

        areas = []
        if len(contours) == 0:
            return None
        else:
            for contour in contours:
                area = cv2.contourArea(contour)
                areas.append(area)
            areas = np.array(areas)

            index = np.argsort(areas)[-len(contours):]
            top_contours = []
            diff_pos = []
            diff_contours = len(contours)

            for i in range(len(contours)):
                top_contours.append(contours[index[i]])
            for c in top_contours:
                diff_pos.append(cv2.boundingRect(c))
            return diff_pos, diff_contours, result

    def cal_similarity(self):
        """
        计算总的图像块数量
        """
        block_width = 81
        block_height = 81
        src_height, src_width = self.src_img.shape[:2]
        cols = ceil(src_width / block_width)
        rows = ceil(src_height / block_height)
        total_blocks = cols * rows

        if self.locate_diff() is None:
            return 100.0
        else:
            diff_pos, diff_contours, result = self.locate_diff()
            diff_blocks_count = 0
            for row in range(rows):
                for col in range(cols):
                    # 计算当前块的边界
                    start_y = row * block_height
                    end_y = min((row + 1) * block_height, src_height)
                    start_x = col * block_width
                    end_x = min((col + 1) * block_width, src_width)
                    block_diff = result[start_y:end_y, start_x:end_x]
                
                    # 检查块内是否有差异像素
                    if cv2.countNonZero(block_diff) > 0:
                        diff_blocks_count += 1
            similarity = (1 - diff_blocks_count / total_blocks) * 100 if total_blocks > 0 else 0
            return similarity
   
    def visualize_diff(self):
        if not self.locate_diff():
            return None
        else:
            diff_pos, diff_contours, result = self.locate_diff()
            overlay_src = self.src_img.copy()
            overlay_dst = self.dst_img.copy()
            for x, y, w, h in diff_pos:
                for step in range(0, w, 10):
                    y_offset = round(np.random.uniform(-5, 5))
                    pt1 = (x + step, y + y_offset)
                    pt2 = (x + step + 45, y + y_offset + h) 
                    cv2.rectangle(overlay_src, pt1, pt2, [0, 255, 0], -1)
                    cv2.rectangle(overlay_dst, pt1, pt2, [249, 72, 247], -1)
                src_img = cv2.addWeighted(self.src_img, 0.75, overlay_src, 0.25, 0)
                dst_img = cv2.addWeighted(self.dst_img, 0.5, overlay_dst, 0.5, 0)
            return src_img, dst_img

if __name__ == "__main__":
    src_img_path = "/Users/didi/Desktop/1.PNG"
    dst_img_path = "/Users/didi/Desktop/2.PNG"
    src_save_path = "/Users/didi/Desktop/1_diff.PNG"
    dct_save_path = "/Users/didi/Desktop/2_diff.PNG"
    matcher = PixelMatch(src_img_path, dst_img_path)
    if not matcher.visualize_diff():
        print("没有检测到差异区域，无法进行可视化") # 点击show diff时候会显示原图或者返回没有检测到差异区域
        exit(0)
    else:
        src_img, dst_img = matcher.visualize_diff()
        cv2.imwrite(src_save_path, src_img)
        cv2.imwrite(dct_save_path, dst_img)
        cv2.imshow("src_img", src_img)
        cv2.imshow("dst_img", dst_img)
        cv2.waitKey(0)
    similarity = matcher.cal_similarity()
    print(f"图像相似度: {similarity:.2f}%")