import os
import peewee_async
# from conf.ci import Jenkins

settings = {
    "db": {
        "user": "didi_ph8u",
        "password": "DbRtlrvAx",
        "host": "10.179.19.154",
        "port": 4859,
        "database": "mitmweb",
        "charset": "utf8mb4"
    }
}

database = peewee_async.MySQLDatabase(
    "visual_match", host="10.179.19.154", port=4859, user="didi_ph8u", password="DbRtlrvAx"
)

# jenkins = Jenkins("http://172.25.176.13:7000", "admin", "Dmtc123*") 
