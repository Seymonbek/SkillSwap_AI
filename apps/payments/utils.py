from django.template.loader import render_to_string
from django.utils import timezone

class InvoiceGenerator:
    """
    Har bir to'lov uchun PDF Invoys generatsiya qilish.
    Global Compliance (Soliq) uchun shart.
    """

    @staticmethod
    def generate_invoice_pdf(transaction):
        """
        Tranzaksiya asosida PDF yaratadi (Hozircha HTML qaytaradi).
        """
        context = {
            'transaction_id': transaction.id,
            'date': transaction.created_at,
            'amount': transaction.amount,
            'currency': transaction.currency,
            'user_name': transaction.user.get_full_name(),
            'user_email': transaction.user.email,
            'description': transaction.description,
            'company_name': 'SkillSwap AI Inc.',
            'company_address': '123 Innovation Dr, Silicon Valley, CA',
        }
        
        # Bu yerda weasyprint yoki xhtml2pdf ishlatish kerak
        # Hozircha shunchaki string qaytaramiz
        invoice_content = f"""
        INVOICE #{transaction.id}
        Date: {transaction.created_at}
        --------------------------------
        Billed To: {transaction.user.email}
        Amount: {transaction.amount} {transaction.currency}
        Description: {transaction.description}
        --------------------------------
        Thank you for using SkillSwap AI!
        """
        return invoice_content