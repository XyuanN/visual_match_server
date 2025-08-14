from tornado.web import url
from apps.match.handler import VisualMatchHandler


urlpattern = [url("/api/visual_match", VisualMatchHandler)]