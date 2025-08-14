from peewee import *
from datetime import datetime
from conf.settings import database


class BaseModel(Model):
    class Meta:
        database = database
    create_time = DateTimeField(default=datetime.now, verbose_name="创建时间")

class Urlschemes(BaseModel):
    group_name = CharField(max_length=50, verbose_name='图像对比实验组名')
    urlscheme = CharField(max_length=256, verbose_name='urlscheme地址')
    is_mock = BooleanField(default=0, verbose_name='mock状态')
    mock_ids = CharField(max_length=256, verbose_name='mock数据id')
    business = CharField(max_length=50, verbose_name='业务线')
    owner = CharField(max_length=50, verbose_name='负责人')
    rdo = CharField(max_length=50, verbose_name='RD 负责人')
    status = BooleanField(default=0, verbose_name='配置状态')
    platform = CharField(max_length=256, verbose_name='平台选择')

