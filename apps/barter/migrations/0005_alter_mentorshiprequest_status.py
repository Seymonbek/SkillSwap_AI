from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('barter', '0004_bartersession_chat_room'),
    ]

    operations = [
        migrations.AlterField(
            model_name='mentorshiprequest',
            name='status',
            field=models.CharField(
                choices=[
                    ('PENDING', 'Taklif yuborildi'),
                    ('NEGOTIATING', 'Vaqt kelishilmoqda'),
                    ('ACCEPTED', 'Qabul qilindi (Obuna faol)'),
                    ('REJECTED', 'Rad etildi'),
                    ('CANCELLED', 'Bekor qilindi'),
                    ('COMPLETED', 'Obuna tugadi'),
                ],
                default='PENDING',
                max_length=20,
            ),
        ),
    ]
