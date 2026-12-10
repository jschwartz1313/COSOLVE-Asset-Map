from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import redirect


class ClosedAccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return False


class InvitedUserSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Allow organization sign-in only for active users created by an administrator."""

    def is_open_for_signup(self, request, sociallogin):
        return False

    def pre_social_login(self, request, sociallogin):
        if sociallogin.is_existing:
            return
        verified_emails = {
            email.email.strip().lower() for email in sociallogin.email_addresses
            if email.verified and email.email.strip()
        }
        if not verified_emails:
            messages.error(request, "Your organization did not provide a verified email address.")
            raise ImmediateHttpResponse(redirect("account_login"))
        # A verified address establishes identity only when it identifies one invitee.
        addresses = Q()
        for email in verified_emails:
            addresses |= Q(email__iexact=email)
        matches = list(get_user_model().objects.filter(addresses, is_active=True)[:2])
        if len(matches) != 1:
            messages.error(
                request,
                "Contact an administrator to confirm your organization sign-in account.",
            )
            raise ImmediateHttpResponse(redirect("account_login"))
        sociallogin.connect(request, matches[0])
