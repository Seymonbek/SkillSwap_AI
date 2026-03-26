from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import timedelta

from apps.users.models import Wallet
from apps.payments.models import PaymentTransaction
from .models import SubscriptionPlan, UserSubscription
from apps.notifications.services import NotificationService
from apps.common.models import AuditLog
import logging

logger = logging.getLogger(__name__)

class SubscriptionService:
    @staticmethod
    @transaction.atomic
    def purchase_subscription(user, plan_slug):
        # 1. Tarifni topamiz
        try:
            plan = SubscriptionPlan.objects.get(slug=plan_slug, is_active=True)
        except SubscriptionPlan.DoesNotExist:
            raise ValidationError("Bunday tarif rejasi mavjud emas yoki arxivlangan.")

        # 2. User hamyonini tekshiramiz (Qulf bilan)
        wallet = Wallet.objects.select_for_update().get(user=user)

        if wallet.usd_balance < plan.price:
            raise ValidationError(f"Mablag' yetarli emas. Sizga {plan.price - wallet.usd_balance} USD kerak.")

        # 3. Pulni yechamiz
        wallet.usd_balance -= plan.price
        wallet.save()

        # 4. Tranzaksiya tarixiga yozamiz (Audit)
        PaymentTransaction.objects.create(
            user=user,
            amount=plan.price,
            currency='USD',
            transaction_type='subscription',
            status='success',
            description=f"Obuna xaridi: {plan.name}"
        )

        # 5. Obunani rasmiylashtiramiz
        subscription, created = UserSubscription.objects.get_or_create(
            user=user,
            defaults={'plan': plan, 'end_date': timezone.now()}
        )

        # Muddatni hisoblash
        duration_days = 30 if plan.duration == 'monthly' else 365

        # Agar eski obunasi bo'lsa va u hali kuchda bo'lsa
        if not created and subscription.is_valid:
            subscription.end_date += timedelta(days=duration_days)
        else:
            # Agar yangi yoki muddati o'tgan bo'lsa:
            subscription.plan = plan
            subscription.start_date = timezone.now()
            subscription.end_date = timezone.now() + timedelta(days=duration_days)
            subscription.is_active = True

        subscription.save()

        # 🔥 YANGI QISM: JONLI XABAR YUBORISH (INTEGRATSIYA)
        # Try-except qo'yamiz, chunki xabar yuborishda xato bo'lsa ham, pul yechilgani bekor bo'lmasin.
        try:
            NotificationService.send_notification(
                user=user,
                title="Tabriklaymiz! 🎉",
                message=f"Siz muvaffaqiyatli '{plan.name}' obunasini faollashtirdingiz!",
                notification_type='SYSTEM',
                action_url='/subscriptions',
                entity_type='subscription',
                entity_id=subscription.id,
            )
        except Exception:
            logger.warning("Subscription notification failed.", exc_info=True)

        AuditLog.objects.create(
            actor=user,
            action='SENSITIVE',
            target_model='UserSubscription',
            target_id=str(subscription.id),
            details={
                'event': 'subscription_purchased',
                'plan_slug': plan.slug,
                'price': str(plan.price),
            }
        )

        return subscription
