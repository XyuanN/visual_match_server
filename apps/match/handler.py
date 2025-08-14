import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
from tools.match import PixelMatch
import json
import uuid
from datetime import datetime
from tornado.web import RequestHandler
from peewee import *
from peewee import fn 
from tools.db import Baseline, MatchResults
import tornado.escape

class BaseHandler(RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.set_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
    
    def options(self):
        # 处理预检请求
        self.set_status(204)
        self.finish()

class VisualMatchHandler(BaseHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.diff_storage_path = '/Users/didi/Document/diff_images'
        
        # 确保diff存储目录存在
        if not os.path.exists(self.diff_storage_path):
            os.makedirs(self.diff_storage_path, exist_ok=True)
    
    def write(self, chunk):
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)

    async def save_diff_image(self, image, image_type, baseline_id):
        """保存diff图片并返回路径url"""
        try:
            # unique_id = str(uuid.uuid4())[:8]
            # filename = f"diff_{image_type}_{baseline_id}_{unique_id}.png"
            filename = f"diff_{image_type}_{baseline_id}.png"
            file_path = os.path.join(self.diff_storage_path, filename)
            cv2.imwrite(file_path, image)
            return file_path
        except Exception as e:
            print(f"保存diff图片失败: {e}")
            return None

    async def get_image_dimensions(self, image_path):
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

    async def get_baselines_by_dimensions(self, width, height):
        """根据尺寸获取所有匹配的baseline"""
        try:
            objects = self.application.objects
            query = Baseline.select().where(
                (Baseline.width == width) & 
                (Baseline.height == height)
            ).order_by(Baseline.id)
            
            baselines = await objects.execute(query)
            result = []
            for baseline in baselines:
                result.append({
                    'id': baseline.id,
                    'create_time': baseline.create_time,
                    'group_name': baseline.group_name,
                    'width': baseline.width,
                    'height': baseline.height,
                    'url': baseline.url,
                    'platform': baseline.platform
                })
            
            return result
        except Exception as e:
            print(f"查询baseline记录失败: {e}")
            return []

    async def save_match_result(self, src_image_url, baseline_id, similarity, 
                               src_diff_path=None, dst_diff_path=None, has_diff=1):
        """保存匹配结果到数据库"""
        try:
            objects = self.application.objects
            
            # 创建匹配结果记录
            match_result = await objects.create(MatchResults,
                src_image_url=src_image_url,
                baseline_id=baseline_id,
                similarity=similarity,
                src_diff_path=src_diff_path,
                dst_diff_path=dst_diff_path,
                has_diff=has_diff
            )
            return match_result.id # match_id是自动生成的主键
            
        except Exception as e:
            print(f"保存匹配结果失败: {e}")
            return None

    async def find_best_match(self, src_image_path):
        """在基线图库中寻找最佳匹配"""
        try:
            # 获取原始图片尺寸
            src_width, src_height = await self.get_image_dimensions(src_image_path)
            if src_width is None or src_height is None:
                return None
            
            baselines = await self.get_baselines_by_dimensions(src_width, src_height)
            if not baselines:
                return {
                    "status": "no_match",
                    "message": f"未找到尺寸为{src_width}x{src_height}的基线图片"
                }
            print(f"找到{len(baselines)}张相同尺寸的基线图片，开始遍历对比...")
            
            best_match = None
            best_similarity = 0
            comparison_results = []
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
                        print(f"找到100%相似的图片: ID {baseline['id']}")
                        return {
                            "status": "perfect_match",
                            "similarity": 100.0,
                            "best_baseline": baseline,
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
                    "message": f"找到最佳匹配，相似度为{best_similarity:.2f}%",
                    "best_baseline": best_match,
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

    def convert_url_to_local_path(self, url):
        try:
            if url.startswith('http://localhost:8081/static/'):
                # 根据你的静态文件映射配置
                filename = url.replace('http://localhost:8081/static/', '')
                local_path = os.path.join('/Users/didi/Desktop', filename)
                return local_path
            else:
                # 如果已经是本地路径，直接返回
                return url
        except Exception as e:
            print(f"URL转换失败: {e}")
            return url
    

    def convert_diff_to_http_url(self, local_path):
        """将本地路径转换为HTTP URL"""
        if not local_path:
            return ""
        
        base_url = "http://localhost:8081"
        
        # 处理diff_images路径
        if "/Users/didi/Document/diff_images/" in local_path:
            filename = os.path.basename(local_path)
            return f"{base_url}/diff_images/{filename}"
            
        return local_path
    
    def convert_baseline_to_http_url(self, local_path, group_name, platform):
        """将本地路径转换为HTTP URL"""
        if not local_path:
            return ""
        
        base_url = "http://localhost:8081"
        
        # 处理奖励页路径
        if "/Users/didi/document/baseline/" in local_path:
            filename = os.path.basename(local_path)
            # print(f"{base_url}/baseline/{group_name}/{platform}/{filename}")
            return f"{base_url}/baseline/{group_name}/{platform}/{filename}"
        
        return local_path

    async def post(self):
        try:
            src_image_path = self.get_argument('src_image_path')
            print(src_image_path)
            # data = tornado.escape.json_decode(self.request.body)
            # src_image_url = data.get('src_image_path')
            # src_image_path = self.convert_url_to_local_path(src_image_url)

            if not src_image_path:
                self.set_status(400)
                self.write({
                    "status": "error", 
                    "message": "src_image_path"
                })
                return
            print(src_image_path)
            try:
                # 在基线图库中寻找最佳匹配
                match_result = await self.find_best_match(src_image_path)
                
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
                    "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    "group_name": match_result['best_baseline']["group_name"],
                    "platform": match_result['best_baseline']["platform"]
                }
                # 如果找到了匹配（无论是100%还是最佳匹配）
                if match_result["status"] in ["perfect_match", "best_match"]:
                    similarity = match_result["similarity"]
                    best_baseline = match_result["best_baseline"]
                    has_diff = 0 if similarity == 100.0 else 1  # 0表示完全相同，1表示有差异
                    group_name = match_result['best_baseline']["group_name"]
                    platform = match_result['best_baseline']["platform"]
                    response_data.update({
                        "similarity": round(similarity, 2),
                        "best_baseline": {
                            "id": best_baseline['id'],
                            "group_name": best_baseline['group_name'],
                            "width": best_baseline['width'],
                            "height": best_baseline['height'],
                            "url": self.convert_baseline_to_http_url(best_baseline['url'], group_name, platform)
                        },
                        "has_diff": has_diff
                    })
                    # print(response_data['best_baseline'])
                    
                    src_diff_path = None
                    dst_diff_path = None
                    
                    # 如果相似度不是100%，生成并保存diff图片
                    if similarity < 100.0:
                        try:
                            matcher = PixelMatch(src_image_path, best_baseline['url'])
                            diff_result = matcher.visualize_diff()
                            
                            if diff_result is not None:
                                src_diff_img, dst_diff_img = diff_result
                                
                                # 保存diff图片
                                src_diff_path = await self.save_diff_image(src_diff_img, 'src', best_baseline['id'])
                                dst_diff_path = await self.save_diff_image(dst_diff_img, 'dst', best_baseline['id'])
                                src_diff_url = self.convert_diff_to_http_url(src_diff_path)
                                dst_diff_url = self.convert_diff_to_http_url(dst_diff_path)
                                
                                if src_diff_path and dst_diff_path:
                                    response_data.update({
                                        "src_diff_url": src_diff_url,
                                        "dst_diff_url": dst_diff_url
                                    })
                                else:
                                    response_data["diff_warning"] = "diff图片保存失败"
                            else:
                                response_data["diff_warning"] = "无法生成diff图片"
                        except Exception as e:
                            response_data["diff_error"] = f"diff生成失败: {str(e)}"
                    
                    # 保存匹配结果到数据库

                    match_id = await self.save_match_result(
                        src_image_path, 
                        best_baseline['id'], 
                        similarity,
                        src_diff_url,
                        dst_diff_url,
                        has_diff
                    )
                    
                    if match_id:
                        response_data["match_id"] = match_id
                        response_data["baseline_id"] = best_baseline['id']
                    else:
                        response_data["db_warning"] = "数据库保存失败"
                
                self.write(response_data)

            except Exception as e:
                self.set_status(500)
                self.write({
                    "status": "error",
                    "message": f"图片处理失败: {str(e)}"
                })

        except Exception as e:
            self.set_status(500)
            self.write({
                "status": "error",
                "message": f"请求处理失败: {str(e)}"
            })