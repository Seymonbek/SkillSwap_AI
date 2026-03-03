# from django.utils import timezone
# from django.utils.deprecation import MiddlewareMixin
#
#
# # ... (Agar tepadagi TokenAuthMiddleware bo'lsa, unga tegma) ...
#
# class UserActivityMiddleware(MiddlewareMixin):
#     """
#     Har bir so'rov (request) kelganda userni 'last_activity' vaqtini yangilaydi
#     va Streak (Olov) ni hisoblaydi.
#     """
#
#     def process_request(self, request):
#         if request.user.is_authenticated:
#             user = request.user
#             now = timezone.now()
#
#             # Agar last_activity bo'lmasa yoki bugun hali kirmagan bo'lsa
#             if not user.last_activity or user.last_activity.date() < now.date():
#
#                 # Agar kecha kirgan bo'lsa -> Streak +1
#                 if user.last_activity and user.last_activity.date() == (now - timezone.timedelta(days=1)).date():
#                     user.streak_days += 1
#
#                 # Agar oradan ko'p vaqt o'tgan bo'lsa (Streak uzildi)
#                 elif not user.last_activity or user.last_activity.date() < (now - timezone.timedelta(days=1)).date():
#                     user.streak_days = 1  # Bugun birinchi kun deb hisoblaymiz
#
#                 # Vaqtni yangilaymiz
#                 user.last_activity = now
#
#                 # update_fields faqat kerakli maydonlarni yangilaydi (Optimazatsiya)
#                 user.save(update_fields=['last_activity', 'streak_days'])