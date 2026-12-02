from allauth.account.signals import authentication_step_completed
from django.dispatch import receiver

from .request_security import STAFF_MFA_SESSION_KEY


@receiver(authentication_step_completed)
def record_staff_mfa(request, user, method, **kwargs):
    if method == "mfa" and user.is_staff:
        request.session[STAFF_MFA_SESSION_KEY] = str(user.pk)
