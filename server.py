import tornado
from tornado import web
from peewee_async import Manager

from conf.urls import urlpattern
# from conf.settings import settings, database, jenkins
from conf.settings import settings, database

if __name__ == "__main__":
    import wtforms_json
    wtforms_json.init()

    # app = web.Application(urlpattern, debug=True, **settings)
    app = web.Application(urlpattern, debug=True)
    app.listen(8081, address='127.0.0.1')

    objects = Manager(database)
    database.set_allow_sync(False)
    app.objects = objects
    # app.jenkins = jenkins
    print("Server started on http://localhost:8081")
    tornado.ioloop.IOLoop.current().start()
    
