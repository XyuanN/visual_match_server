import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tornado.web
import tornado.ioloop
import cv2
import numpy as np
import os
import json
import pymysql
import uuid
from datetime import datetime
from apps.tools.bar_crop import BarCropping
from math import ceil

# 数据库配置
DB_CONFIG = {
    "user": "didi_ph8u",
    "password": "DbRtlrvAx",
    "host": "10.179.19.154",
    "port": 4859,
    "database": "mitmweb",
    "charset": "utf8mb4"
}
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


class DatabaseManager:
    def __init__(self, config):
        self.config = config
        
    def get_connection(self):
        """获取数据库连接"""
        try:
            connection = pymysql.connect(**self.config)
            return connection
        except Exception as e:
            print(f"数据库连接失败: {e}")
            return None
    
    def get_baselines_by_dimensions(self, width, height):
        """根据尺寸获取所有匹配的baseline记录"""
        connection = self.get_connection()
        if not connection:
            return []
            
        try:
            with connection.cursor(pymysql.cursors.DictCursor) as cursor:
                sql = "SELECT * FROM visual_match.baseline WHERE width = %s AND height = %s ORDER BY id"
                cursor.execute(sql, (width, height))
                results = cursor.fetchall()
                return results
        except Exception as e:
            print(f"查询baseline记录失败: {e}")
            return []
        finally:
            connection.close()
    
    def save_best_match_result(self, src_image_path, best_baseline, similarity, src_diff_path=None, dst_diff_path=None):
        """保存最佳匹配结果到数据库"""
        connection = self.get_connection()
        if not connection:
            return None
            
        try:
            with connection.cursor() as cursor:
                # 保存匹配结果
                sql = """
                INSERT INTO visual_match.match_results 
                (src_image_path, best_baseline_id, similarity, src_diff_path, dst_diff_path) 
                VALUES (%s, %s, %s, %s, %s, %s)
                """
                # current_time = datetime.now().strftime('%Y-%-m-%-d %H:%M:%S')
                cursor.execute(sql, (
                    src_image_path,
                    best_baseline['id'],
                    similarity,
                    src_diff_path,
                    dst_diff_path,
                ))
                
                match_id = cursor.lastrowid
            connection.commit()
            return match_id
            
        except Exception as e:
            print(f"保存匹配结果失败: {e}")
            connection.rollback()
            return None
        finally:
            connection.close()


class VisualMatchHandler(tornado.web.RequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.db_manager = DatabaseManager(DB_CONFIG)
        self.diff_storage_path = '/Users/didi/Document/diff_images'  # diff图片存储目录
        
        # 确保diff存储目录存在
        if not os.path.exists(self.diff_storage_path):
            os.makedirs(self.diff_storage_path, exist_ok=True)
    
    def write(self, chunk):
        """重写write方法，确保中文正确显示"""
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)

    # def save_temp_file(self, file_body, suffix='.png'):
    #     """保存临时文件并返回路径"""
    #     try:
    #         temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    #         temp_file.write(file_body)
    #         temp_file.close()
    #         return temp_file.name
    #     except Exception as e:
    #         print(f"保存临时文件失败: {e}")
    #         return None

    # def cleanup_temp_files(self, *file_paths):
    #     """清理临时文件"""
    #     for file_path in file_paths:
    #         try:
    #             if file_path and os.path.exists(file_path):
    #                 os.unlink(file_path)
    #         except Exception as e:
    #             print(f"清理临时文件失败: {e}")

    def save_diff_image(self, image, image_type, baseline_id):
        """保存diff图片到本地并返回路径"""
        try:
            # 生成唯一文件名
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            unique_id = str(uuid.uuid4())[:8]
            filename = f"diff_{image_type}_{baseline_id}_{timestamp}_{unique_id}.png"
            file_path = os.path.join(self.diff_storage_path, filename)
            
            # 保存图片
            cv2.imwrite(file_path, image)
            return file_path
        except Exception as e:
            print(f"保存diff图片失败: {e}")
            return None

    def get_image_dimensions(self, image_path):
        """获取图片尺寸"""
        try:
            image = cv2.imread(image_path)
            if image is not None:
                height, width = image.shape[:2]
                return width, height
            return None, None
        except Exception as e:
            print(f"获取图片尺寸失败: {e}")
            return None, None

    def find_best_match(self, src_image_path):
        """在基线图库中寻找最佳匹配"""
        try:
            # 获取原始图片尺寸
            src_width, src_height = self.get_image_dimensions(src_image_path)
            if src_width is None or src_height is None:
                return None
            
            print(f"原始图片尺寸: {src_width}x{src_height}")
            
            # 获取相同尺寸的所有baseline图片
            baselines = self.db_manager.get_baselines_by_dimensions(src_width, src_height)
            
            if not baselines:
                return {
                    "status": "no_match",
                    "message": f"未找到尺寸为{src_width}x{src_height}的基线图片"
                }
            
            print(f"找到{len(baselines)}张相同尺寸的基线图片，开始遍历对比...")
            
            best_match = None
            best_similarity = 0
            comparison_results = []
            
            # 遍历所有匹配尺寸的baseline图片
            for i, baseline in enumerate(baselines):
                baseline_path = baseline['url']
                
                # 检查baseline图片是否存在
                if not os.path.exists(baseline_path):
                    print(f"跳过不存在的图片: {baseline_path}")
                    continue
                
                try:
                    # 进行图片对比
                    matcher = PixelMatch(src_image_path, baseline_path)
                    similarity = matcher.cal_similarity()
                    
                    comparison_results.append({
                        "baseline_id": baseline['id'],
                        "group_name": baseline['group_name'],
                        "similarity": similarity,
                        "baseline_path": baseline_path
                    })
                    
                    print(f"第{i+1}张图片 (ID:{baseline['id']}, {baseline['group_name']}): 相似度 {similarity:.2f}%")
                    
                    # 如果找到100%相似度，立即返回
                    if similarity == 100.0:
                        print(f"✅ 找到100%相似的图片: ID {baseline['id']}")
                        return {
                            "status": "perfect_match",
                            "similarity": 100.0,
                            "best_baseline": baseline,
                            "message": "找到完全相同的基线图片",
                            "comparison_count": i + 1,
                            "all_comparisons": comparison_results
                        }
                    
                    # 更新最佳匹配
                    if similarity > best_similarity:
                        best_similarity = similarity
                        best_match = baseline
                        
                except Exception as e:
                    print(f"对比图片失败 (ID:{baseline['id']}): {e}")
                    continue
            
            # 返回最佳匹配结果
            if best_match:
                return {
                    "status": "best_match",
                    "similarity": best_similarity,
                    "best_baseline": best_match,
                    "message": f"找到最佳匹配，相似度为{best_similarity:.2f}%",
                    "comparison_count": len(baselines),
                    "all_comparisons": comparison_results
                }
            else:
                return {
                    "status": "no_valid_match",
                    "message": "未找到有效的匹配结果"
                }
                
        except Exception as e:
            print(f"寻找最佳匹配失败: {e}")
            return {
                "status": "error",
                "message": f"匹配过程出错: {str(e)}"
            }

    def post(self):
        try:
            # 检查上传的原始图片
            if 'src_image' not in self.request.files:
                self.set_status(400)
                self.write({
                    "status": "error",
                    "message": "缺少原始图片文件：src_image"
                })
                return

            # 获取上传的图片文件
            src_file_info = self.request.files['src_image'][0]
            src_file_body = src_file_info['body']

            # 保存为临时文件用于处理
            # src_temp_path = self.save_temp_file(src_file_body)
            # if not src_temp_path:
            #     self.set_status(500)
            #     self.write({
            #         "status": "error",
            #         "message": "临时文件保存失败"
            #     })
            #     return

            try:
                # 在基线图库中寻找最佳匹配
                src_path = "/Users/didi/Desktop/2.PNG"  #先写死
                match_result = self.find_best_match(src_path)
                
                if not match_result:
                    self.write({
                        "status": "error",
                        "message": "匹配过程失败"
                    })
                    return
                
                # 准备基础响应数据
                response_data = {
                    "status": match_result["status"],
                    "message": match_result["message"],
                    "timestamp": datetime.now().strftime('%Y-%-m-%-d %H:%M:%S'),
                    "comparison_count": match_result.get("comparison_count", 0)
                }
                
                # 如果找到了匹配（无论是100%还是最佳匹配）
                if match_result["status"] in ["perfect_match", "best_match"]:
                    similarity = match_result["similarity"]
                    best_baseline = match_result["best_baseline"]
                    
                    response_data.update({
                        "similarity": round(similarity, 2),
                        "best_baseline": {
                            "id": best_baseline['id'],
                            "group_name": best_baseline['group_name'],
                            "width": best_baseline['width'],
                            "height": best_baseline['height'],
                            "url": best_baseline['url']
                        }
                    })
                    
                    # 如果相似度不是100%，生成并保存diff图片
                    if similarity < 100.0:
                        try:
                            matcher = PixelMatch(src_path, best_baseline['url'])
                            diff_result = matcher.visualize_diff()
                            
                            if diff_result is not None:
                                src_diff_img, dst_diff_img = diff_result
                                
                                # 保存diff图片
                                src_diff_path = self.save_diff_image(src_diff_img, 'src', best_baseline['id'])
                                dst_diff_path = self.save_diff_image(dst_diff_img, 'dst', best_baseline['id'])
                                
                                if src_diff_path and dst_diff_path:
                                    # 保存匹配结果到数据库
                                    match_id = self.db_manager.save_best_match_result(
                                        src_path, best_baseline, similarity, 
                                        src_diff_path, dst_diff_path
                                    )
                                    
                                    response_data.update({
                                        "has_diff": 0,
                                        "match_id": match_id,
                                        "src_diff_path": src_diff_path,
                                        "dst_diff_path": dst_diff_path
                                    })
                                else:
                                    response_data["diff_warning"] = "diff图片保存失败"
                            else:
                                response_data["diff_warning"] = "无法生成diff图片"
                        except Exception as e:
                            response_data["diff_error"] = f"diff生成失败: {str(e)}"
                    else:
                        # 100%相似度，也保存匹配记录但不生成diff
                        match_id = self.db_manager.save_best_match_result(
                            src_path, best_baseline, similarity
                        )
                        response_data.update({
                            "has_diff": 1,
                            "match_id": match_id
                        })
                
                # 添加详细对比信息（可选）
                if "all_comparisons" in match_result:
                    response_data["comparison_details"] = match_result["all_comparisons"]
                
                self.write(response_data)

            except Exception as e:
                self.set_status(500)
                self.write({
                    "status": "error",
                    "message": f"图片处理失败: {str(e)}"
                })

            finally:
                # 清理临时文件
                self.cleanup_temp_files(src_path)

        except Exception as e:
            self.set_status(500)
            self.write({
                "status": "error",
                "message": f"请求处理失败: {str(e)}"
            })

if __name__ == "__main__":
    import wtforms_json
    wtforms_json.init()
    url = tornado.web.url("/api/visual_match", VisualMatchHandler)
    app = tornado.web.Application(
        [url],)
    app.listen(8081)

    print("Server started on http://localhost:8081")
    tornado.ioloop.IOLoop.current().start()