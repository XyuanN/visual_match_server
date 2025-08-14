from tornado.web import url
from apps.upload.handler import BaselineHandler


urlpattern = [url("/api/addbaseline", BaselineHandler)]