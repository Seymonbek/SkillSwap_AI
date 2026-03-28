from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('chat', '0005_chatroom_avatar_chatroom_can_add_participants_and_more'),
        ('barter', '0003_bartersession_earned_tokens_bartersession_ended_at_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='bartersession',
            name='chat_room',
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=models.SET_NULL,
                related_name='barter_session',
                to='chat.chatroom',
                verbose_name='Sessiya chat xonasi',
            ),
        ),
    ]
