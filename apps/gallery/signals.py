from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import ConsentPhoto


@receiver(post_delete, sender=ConsentPhoto)
def delete_photo_file(sender, instance, **kwargs):
    """Verilənlər bazasından silinən şəklin faylı diskdə də silinir."""
    if instance.image:
        instance.image.delete(save=False)
