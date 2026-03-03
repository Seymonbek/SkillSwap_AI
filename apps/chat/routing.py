# from django.urls import re_path
# from . import consumers
#
# websocket_urlpatterns = [
#     # UUID formatidagi room_id ni qabul qiladi
#     re_path(r'ws/chat/(?P<room_id>[0-9a-f-]+)/$', consumers.ChatConsumer.as_asgi()),]

from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # [^/]+ degani: "Slash / belgisidan boshqa har qanday narsani qabul qil" degani.
    # Bu UUID ni ham, raqamni ham, harfni ham ushlaydi. Xato qilish qiyin.
    re_path(r'ws/chat/(?P<room_id>[^/]+)/$', consumers.ChatConsumer.as_asgi()),
]