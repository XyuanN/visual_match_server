import tornado.web
import tornado.ioloop
import os
import json
from datetime import datetime
from PIL import Image
import io
from peewee import *
from conf.settings import database  # 假设数据库配置在这里

# 定义数据库模型
class Baseline(Model):
    create_time = CharField()
    group_name = CharField()
    width = IntegerField()
    height = IntegerField()
    url = CharField()  # 对应原来的file_path
    platform = CharField()
    
    class Meta:
        database = database
        table_name = 'baseline'  # 指定表名
        schema = 'visual_match'  # 指定schema

class AddBaselineHandler(tornado.web.RequestHandler):
    def write(self, chunk):
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)
    
    async def post(self):
        try:
            # 获取数据库管理器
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
            
            # 使用异步方式插入数据库记录
            db_success = True
            record_id = None
            try:
                # 创建数据库记录
                record = await objects.create(Baseline,
                    create_time=current_time,
                    group_name=groupname,
                    width=width,
                    height=height,
                    url=file_path,
                    platform=mobile_os
                )
                record_id = record.id
            except Exception as e:
                print(f"数据库插入失败：{e}")
                db_success = False
            
            # 返回成功响应
            response_data = {
                "status": "success",
                "message": "文件上传成功",
                "filename": new_filename,
                "groupname": groupname,
                "mobile_os": mobile_os,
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


# 可选：添加其他相关的Handler
class BaselineQueryHandler(tornado.web.RequestHandler):
    """查询baseline记录的Handler"""
    
    def write(self, chunk):
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)
    
    async def get(self):
        """获取baseline记录列表"""
        try:
            objects = self.application.objects
            
            # 获取查询参数
            group_name = self.get_argument('group_name', None)
            platform = self.get_argument('platform', None)
            page = int(self.get_argument('page', 1))
            per_page = int(self.get_argument('per_page', 10))
            
            # 构建查询
            query = Baseline.select()
            
            if group_name:
                query = query.where(Baseline.group_name == group_name)
            if platform:
                query = query.where(Baseline.platform == platform)
            
            # 添加分页
            offset = (page - 1) * per_page
            query = query.offset(offset).limit(per_page)
            
            # 执行查询
            records = await objects.execute(query)
            
            # 转换为字典列表
            result_list = []
            for record in records:
                result_list.append({
                    'id': record.id,
                    'create_time': record.create_time,
                    'group_name': record.group_name,
                    'width': record.width,
                    'height': record.height,
                    'url': record.url,
                    'platform': record.platform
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
    
    async def delete(self, record_id):
        """删除指定的baseline记录"""
        try:
            objects = self.application.objects
            
            # 查找记录
            try:
                record = await objects.get(Baseline, Baseline.id == record_id)
                
                # 删除文件（如果存在）
                if os.path.exists(record.url):
                    os.remove(record.url)
                
                # 删除数据库记录
                query = Baseline.delete().where(Baseline.id == record_id)
                await objects.execute(query)
                
                self.write({
                    'status': 'success',
                    'message': f'记录 {record_id} 删除成功'
                })
                
            except Baseline.DoesNotExist:
                self.set_status(404)
                self.write({
                    'error': '记录不存在',
                    'record_id': record_id
                })
                
        except Exception as e:
            self.set_status(500)
            self.write({
                'error': '删除失败',
                'message': str(e)
            })


# 事务处理示例Handler
class BaselineTransactionHandler(tornado.web.RequestHandler):
    """演示事务处理的Handler"""
    
    def write(self, chunk):
        if isinstance(chunk, dict):
            chunk = json.dumps(chunk, ensure_ascii=False, indent=2)
            self.set_header("Content-Type", "application/json; charset=UTF-8")
        super().write(chunk)
    
    async def post(self):
        """批量上传并使用事务确保数据一致性"""
        try:
            objects = self.application.objects
            
            # 获取批量数据
            batch_data = json.loads(self.request.body)
            
            if not isinstance(batch_data, list):
                self.set_status(400)
                self.write({"error": "请求数据应为数组格式"})
                return
            
            created_records = []
            
            # 使用事务处理批量插入
            async with objects.database.atomic_async():
                for data in batch_data:
                    record = await objects.create(Baseline,
                        create_time=data.get('create_time', datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                        group_name=data['group_name'],
                        width=data['width'],
                        height=data['height'],
                        url=data['url'],
                        platform=data['platform']
                    )
                    created_records.append({
                        'id': record.id,
                        'group_name': record.group_name,
                        'platform': record.platform
                    })
            
            self.write({
                'status': 'success',
                'message': f'成功创建{len(created_records)}条记录',
                'records': created_records
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                'error': '批量创建失败',
                'message': str(e)
            })