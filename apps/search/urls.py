from tornado.web import url
from apps.search.handler import DiffSearchHandler


urlpattern = [url("/api/search_diff", DiffSearchHandler)]