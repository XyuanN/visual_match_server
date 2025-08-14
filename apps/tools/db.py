import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime
from peewee import *
from conf.settings import database

# 定义数据库模型
class Baseline(Model):
    """基线图片模型"""
    create_time = CharField()
    group_name = CharField()
    width = IntegerField()
    height = IntegerField()
    url = CharField() 
    platform = CharField()
    
    class Meta:
        database = database
        table_name = 'baseline'
        schema = 'visual_match'

class MatchResults(Model):
    """匹配结果模型"""
    src_image_url = CharField()
    baseline_id = IntegerField()
    similarity = FloatField()
    src_diff_path = CharField(null=True)
    dst_diff_path = CharField(null=True)
    has_diff = IntegerField(default=1) # 0表示完全相同，1表示有差异
    create_time = DateTimeField(default=datetime.now)
    
    class Meta:
        database = database
        table_name = 'task'
        schema = 'visual_match'