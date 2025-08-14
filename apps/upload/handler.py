
import os
import io
import json
from datetime import datetime
from PIL import Image
from tornado.web import RequestHandler
from peewee import *
from conf.settings import database
from apps.tools.db import Baseline
import cv2

class BaselineHandler(RequestHandler):
    def write(self, chunk):
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)

    async def post(self):
        try:
            objects = self.application.objects
            # 获取上传的文件
            if 'myfile' not in self.request.files:
                self.set_status(400)
                self.write({"error": "没有找到上传文件"})
                return
            
            file_info = self.request.files['myfile'][0]
            filename = file_info['filename']
            file_body = file_info['body']
            
            # 获取必要参数
            groupname = self.get_argument('groupname', '')
            mobile = self.get_argument('mobile', '')    
            
            if not groupname:
                self.set_status(400)
                self.write({"error": "groupname参数不能为空"})
                return
                
            if not mobile:
                self.set_status(400)
                self.write({"error": "mobile参数不能为空"})
                return
            
            # 获取图片尺寸
            try:
                image = Image.open(io.BytesIO(file_body))
                width, height = image.size
                image_size = f"{width}x{height}"
            except Exception as e:
                self.set_status(400)
                self.write({"error": f"无法获取图片尺寸: {str(e)}"})
                return
            
            # 存储图片
            base_upload_dir = '/Users/didi/document/baseline'
            # target_dir = os.path.join(type, os.path.join(os.path.join(base_upload_dir, groupname), mobile))
            target_dir = os.path.join(base_upload_dir, groupname, mobile)
            if not os.path.exists(target_dir):
                os.makedirs(target_dir, exist_ok=True)
            file_extension = os.path.splitext(filename)[1]
            new_filename = f"{groupname}_{mobile}_{image_size}{file_extension}"
            file_path = os.path.join(target_dir, new_filename)
            with open(file_path, 'wb') as f:
                f.write(file_body)
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            db_success = True
            record_id = None
            try:
                # 创建数据库记录
                record = await objects.create(Baseline,
                    create_time = current_time,
                    group_name = groupname,
                    width = width,
                    height = height,
                    url = file_path,
                    platform = mobile
                )
                record_id = record.id
            except Exception as e:
                print(f"数据库插入失败：{e}")
                db_success = False

            response_data = {
                "status": "success",
                "message": "文件上传成功",
                "filename": new_filename,
                "groupname": groupname,
                "platform": mobile,
                "image_width": width,
                "image_height": height,
                "upload_time": current_time,
                "db_success": db_success
            }
            
            if record_id:
                response_data["record_id"] = record_id
                
            if not db_success:
                response_data["warning"] = "数据库插入失败"
                
            self.write(response_data)
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "error": "文件上传失败",
                "message": str(e)
            })