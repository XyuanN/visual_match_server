from apps.match.urls import urlpattern as match_urls
from apps.upload.urls import urlpattern as upload_urls
from apps.search.urls import urlpattern as diff_urls
from tornado.web import StaticFileHandler

urlpattern = [
    (r"/static/(.*)", StaticFileHandler, {"path": "/Users/didi/Desktop"}),
    (r"/diff_images/(.*)", StaticFileHandler, {"path": "/Users/didi/document/diff_images"}),
    (r"/baseline/(.*)", StaticFileHandler, {"path": "/Users/didi/document/baseline"})
]
urlpattern += match_urls
urlpattern += upload_urls
urlpattern += diff_urls