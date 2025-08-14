import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from apps.tools.match import PixelMatch
import json
import uuid
from datetime import datetime, timedelta
from tornado.web import RequestHandler
from peewee import *
from peewee import fn  # 用于聚合函数
from conf.settings import database  # 假设数据库配置在这里

# 定义数据库模型
class Baseline(Model):
    """基线图片模型"""
    create_time = CharField()
    group_name = CharField()
    width = IntegerField()
    height = IntegerField()
    url = CharField()  # 图片路径
    platform = CharField()
    
    class Meta:
        database = database
        table_name = 'baseline'
        schema = 'visual_match'

class MatchResults(Model):
    """匹配结果模型"""
    src_image_path = CharField()
    baseline_id = IntegerField()  # 对应best_baseline_id
    similarity = FloatField()
    src_diff_path = CharField(null=True)
    dst_diff_path = CharField(null=True)
    has_diff = IntegerField(default=0)  # 0表示有差异，1表示完全相同
    create_time = DateTimeField(default=datetime.now)
    
    class Meta:
        database = database
        table_name = 'match_results'
        schema = 'visual_match'

class VisualMatchHandler(RequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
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

    async def get_baselines_by_dimensions(self, width, height):
        """根据尺寸获取所有匹配的baseline记录"""
        try:
            objects = self.application.objects
            query = Baseline.select().where(
                (Baseline.width == width) & 
                (Baseline.height == height)
            ).order_by(Baseline.id)
            
            baselines = await objects.execute(query)
            
            # 转换为字典列表，保持与原代码兼容
            result = []
            for baseline in baselines:
                result.append({
                    'id': baseline.id,
                    'group_name': baseline.group_name,
                    'width': baseline.width,
                    'height': baseline.height,
                    'url': baseline.url,
                    'platform': baseline.platform,
                    'create_time': baseline.create_time
                })
            
            return result
        except Exception as e:
            print(f"查询baseline记录失败: {e}")
            return []

    async def save_match_result(self, src_image_path, baseline_id, similarity, 
                               src_diff_path=None, dst_diff_path=None, has_diff=0):
        """保存匹配结果到数据库"""
        try:
            objects = self.application.objects
            
            # 创建匹配结果记录
            match_result = await objects.create(MatchResults,
                src_image_path=src_image_path,
                baseline_id=baseline_id,
                similarity=similarity,
                src_diff_path=src_diff_path,
                dst_diff_path=dst_diff_path,
                has_diff=has_diff
            )
            
            return match_result.id
            
        except Exception as e:
            print(f"保存匹配结果失败: {e}")
            return None

    async def find_best_match(self, src_image_path):
        """在基线图库中寻找最佳匹配"""
        try:
            # 获取原始图片尺寸
            src_width, src_height = self.get_image_dimensions(src_image_path)
            if src_width is None or src_height is None:
                return None
            
            print(f"原始图片尺寸: {src_width}x{src_height}")
            
            # 获取相同尺寸的所有baseline图片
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

    async def post(self):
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

            try:
                # 在基线图库中寻找最佳匹配
                src_path = "/Users/didi/Desktop/2.PNG"  # 先写死，实际应该保存上传的文件
                match_result = await self.find_best_match(src_path)
                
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
                    "comparison_count": match_result.get("comparison_count", 0)
                }
                
                # 如果找到了匹配（无论是100%还是最佳匹配）
                if match_result["status"] in ["perfect_match", "best_match"]:
                    similarity = match_result["similarity"]
                    best_baseline = match_result["best_baseline"]
                    has_diff = 1 if similarity == 100.0 else 0  # 1表示完全相同，0表示有差异
                    
                    response_data.update({
                        "similarity": round(similarity, 2),
                        "best_baseline": {
                            "id": best_baseline['id'],
                            "group_name": best_baseline['group_name'],
                            "width": best_baseline['width'],
                            "height": best_baseline['height'],
                            "url": best_baseline['url']
                        },
                        "has_diff": has_diff
                    })
                    
                    src_diff_path = None
                    dst_diff_path = None
                    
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
                                    response_data.update({
                                        "src_diff_path": src_diff_path,
                                        "dst_diff_path": dst_diff_path
                                    })
                                else:
                                    response_data["diff_warning"] = "diff图片保存失败"
                            else:
                                response_data["diff_warning"] = "无法生成diff图片"
                        except Exception as e:
                            response_data["diff_error"] = f"diff生成失败: {str(e)}"
                    
                    # 保存匹配结果到数据库
                    match_id = await self.save_match_result(
                        src_path, 
                        best_baseline['id'], 
                        similarity,
                        src_diff_path,
                        dst_diff_path,
                        has_diff
                    )
                    
                    if match_id:
                        response_data["match_id"] = match_id
                        response_data["baseline_id"] = best_baseline['id']
                    else:
                        response_data["db_warning"] = "数据库保存失败"
                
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

        except Exception as e:
            self.set_status(500)
            self.write({
                "status": "error",
                "message": f"请求处理失败: {str(e)}"
            })


# 额外的查询Handler，用于查看匹配历史
class MatchHistoryHandler(RequestHandler):
    """匹配历史查询Handler"""
    
    def write(self, chunk):
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)
    
    async def get(self):
        """获取匹配历史记录"""
        try:
            objects = self.application.objects
            
            # 获取查询参数
            baseline_id = self.get_argument('baseline_id', None)
            has_diff = self.get_argument('has_diff', None)
            page = int(self.get_argument('page', 1))
            per_page = int(self.get_argument('per_page', 10))
            
            # 构建查询
            query = MatchResults.select()
            
            if baseline_id:
                query = query.where(MatchResults.baseline_id == baseline_id)
            if has_diff is not None:
                query = query.where(MatchResults.has_diff == int(has_diff))
            
            # 按创建时间倒序排列
            query = query.order_by(MatchResults.create_time.desc())
            
            # 添加分页
            offset = (page - 1) * per_page
            query = query.offset(offset).limit(per_page)
            
            # 执行查询
            records = await objects.execute(query)
            
            # 转换为字典列表
            result_list = []
            for record in records:
                result_list.append({
                    'match_id': record.id,
                    'src_image_path': record.src_image_path,
                    'baseline_id': record.baseline_id,
                    'similarity': record.similarity,
                    'src_diff_path': record.src_diff_path,
                    'dst_diff_path': record.dst_diff_path,
                    'has_diff': record.has_diff,
                    'create_time': record.create_time.strftime('%Y-%m-%d %H:%M:%S')
                })
            
            self.write({
                'status': 'success',
                'data': result_list,
                'page': page,
                'per_page': per_page
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                'error': '查询失败',
                'message': str(e)
            })

    async def delete(self, match_id):
        """删除匹配记录"""
        try:
            objects = self.application.objects
            
            # 查找记录
            try:
                record = await objects.get(MatchResults, MatchResults.id == match_id)
                
                # 删除相关的diff图片文件（如果存在）
                if record.src_diff_path and os.path.exists(record.src_diff_path):
                    os.remove(record.src_diff_path)
                if record.dst_diff_path and os.path.exists(record.dst_diff_path):
                    os.remove(record.dst_diff_path)
                
                # 删除数据库记录
                query = MatchResults.delete().where(MatchResults.id == match_id)
                await objects.execute(query)
                
                self.write({
                    'status': 'success',
                    'message': f'匹配记录 {match_id} 删除成功'
                })
                
            except MatchResults.DoesNotExist:
                self.set_status(404)
                self.write({
                    'error': '记录不存在',
                    'match_id': match_id
                })
                
        except Exception as e:
            self.set_status(500)
            self.write({
                'error': '删除失败',
                'message': str(e)
            })


# 统计分析Handler
class MatchStatsHandler(RequestHandler):
    """匹配统计分析Handler"""
    
    def write(self, chunk):
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)
    
    async def get(self):
        """获取匹配统计信息"""
        try:
            objects = self.application.objects
            
            # 总匹配次数
            total_matches = await objects.scalar(
                MatchResults.select().count()
            )
            
            # 完全匹配次数（相似度100%）
            perfect_matches = await objects.scalar(
                MatchResults.select().where(MatchResults.has_diff == 1).count()
            )
            
            # 有差异的匹配次数
            diff_matches = await objects.scalar(
                MatchResults.select().where(MatchResults.has_diff == 0).count()
            )
            
            # 平均相似度
            avg_similarity = await objects.scalar(
                MatchResults.select(fn.AVG(MatchResults.similarity))
            )
            
            # 最近7天的匹配次数
            seven_days_ago = datetime.now() - timedelta(days=7)
            recent_matches = await objects.scalar(
                MatchResults.select().where(
                    MatchResults.create_time >= seven_days_ago
                ).count()
            )
            
            # 最常匹配的baseline
            top_baselines = await objects.execute(
                MatchResults.select(
                    MatchResults.baseline_id, 
                    fn.COUNT(MatchResults.baseline_id).alias('match_count')
                ).group_by(MatchResults.baseline_id)
                .order_by(fn.COUNT(MatchResults.baseline_id).desc())
                .limit(5)
            )
            
            top_baseline_list = []
            for item in top_baselines:
                top_baseline_list.append({
                    'baseline_id': item.baseline_id,
                    'match_count': item.match_count
                })
            
            self.write({
                'status': 'success',
                'stats': {
                    'total_matches': total_matches,
                    'perfect_matches': perfect_matches,
                    'diff_matches': diff_matches,
                    'avg_similarity': round(avg_similarity or 0, 2),
                    'recent_matches_7days': recent_matches,
                    'top_matched_baselines': top_baseline_list
                }
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                'error': '统计查询失败',
                'message': str(e)
            })