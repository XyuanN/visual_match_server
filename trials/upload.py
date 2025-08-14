import tornado.web
import tornado.ioloop
import os
import json
from datetime import datetime
from PIL import Image
import io
import pymysql

DB_CONFIG = {
    "user": "didi_ph8u",
    "password": "DbRtlrvAx",
    "host": "10.179.19.154",
    "port": 4859,
    "database": "mitmweb",
    "charset": "utf8mb4"
}

class DatabaseManager:
    def __init__(self, config):
        self.config = config

    def get_connection(self):
        try:
            connection = pymysql.connect(**self.config)
            return connection                
        except Exception as e:
            print(f"数据库连接失败：{e}")
            return None
    
    def insert_record(self, data):
        connection = self.get_connection()
        if not connection:
            return False
        
        try:
            with connection.cursor() as cursor:
                sql = "INSERT INTO visual_match.baseline (create_time, group_name, width, height, url, platform) VALUES (%s, %s, %s, %s, %s, %s)"
                cursor.execute(sql, (
                    data['create_time'],
                    data['groupname'],
                    data['width'],
                    data['height'],
                    data['file_path'],
                    data['platform']
                ))
            connection.commit()
            return True
        except Exception as e:
            print(f"插入记录失败：{e}")
            connection.rollback()
            return False
        finally:
            connection.close()

class AddBaselineHandler(tornado.web.RequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.db_manager = DatabaseManager(DB_CONFIG)

    def write(self, chunk):
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)
    
    def post(self):
        try:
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
            mobile_os = self.get_argument('mobile_os', '')  # 新增手机系统参数
            
            if not groupname:
                self.set_status(400)
                self.write({"error": "groupname参数不能为空"})
                return
                
            if not mobile_os:
                self.set_status(400)
                self.write({"error": "mobile_os参数不能为空"})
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
            
            # 定义基础上传目录
            base_upload_dir = '/Users/didi/Document'  # 根据实际情况修改
            
            # 根据groupname创建目标文件夹
            target_dir = os.path.join(base_upload_dir, groupname)
            
            # 确保目标目录存在
            if not os.path.exists(target_dir):
                os.makedirs(target_dir, exist_ok=True)
            
            # 根据groupname、手机系统和图片尺寸构成文件名
            file_extension = os.path.splitext(filename)[1]
            # 清理文件名中的特殊字符，替换为下划线
            safe_groupname = groupname.replace("-", "_").replace(" ", "_")
            safe_mobile_os = mobile_os.replace(" ", "_")
            
            # 构造新文件名：groupname_手机系统_尺寸.扩展名
            new_filename = f"{safe_groupname}_{safe_mobile_os}_{image_size}{file_extension}"
            
            # 完整的文件保存路径
            file_path = os.path.join(target_dir, new_filename)
            
            # 保存文件
            with open(file_path, 'wb') as f:
                f.write(file_body)
            
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            db_data = {
                "groupname": groupname,
                "width": width,
                "height": height,
                "file_path": file_path,
                "create_time": current_time,
                "platform": mobile_os  
            }
            db_success = self.db_manager.insert_record(db_data)
           # 返回成功响应
            response_data = {
                "status": "success",
                "message": "文件上传成功",
                "filename": new_filename,
                "groupname": groupname,
                "mobile_os": mobile_os,
                "image_width": width,
                "image_height": height,
                "upload_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "db_success": db_success
            }
            if not db_success:
                response_data["warning"] = "数据库插入失败"
            self.write(response_data)
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "error": "文件上传失败",
                "message": str(e)
            })
