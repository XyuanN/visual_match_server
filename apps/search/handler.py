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
from tools.db import MatchResults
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

class DiffSearchHandler(BaseHandler):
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
    
    async def search_diff(self, src_image_url):
        try:
            objects = self.application.objects
            query = MatchResults.select().where(
                (MatchResults.src_image_url == src_image_url)
            ).order_by(MatchResults.task_id)
            
            diff_results = await objects.execute(query)
            result = []
            for diff in diff_results:
                result.append({
                    'similarity': diff_results.similarity,
                    'src_diff_url': diff_results.src_diff_url,
                    'dst_diff_url': diff_results.dst_diff_url,
                    'has_diff': diff_results.has_diff,
                    'create_time': diff_results.create_time
                })
            return result
        except Exception as e:
            print(f"查询baseline记录失败: {e}")
            return []

    async def post(self):
        try:
            data = tornado.escape.json_decode(self.request.body)
            src_image_url = data.get('target_image')
            result = await self.search_diff(src_image_url)
            response_data = {
                    'similarity': result['similarity'],
                    'src_diff_url': result['src_diff_url'],
                    'dst_diff_url': result['dst_diff_url'],
                    'has_diff': result['has_diff'],
                    'create_time': result['create_time']
                }
            self.write(response_data)
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "status": "error",
                "message": f"搜索失败: {str(e)}"
            })

