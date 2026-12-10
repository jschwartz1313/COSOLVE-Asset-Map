from types import SimpleNamespace
from unittest.mock import Mock, patch

from allauth.core.exceptions import ImmediateHttpResponse
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from apps.core.adapters import InvitedUserSocialAccountAdapter


class InvitedSignInTests(TestCase):
    def setUp(self):
        self.request = RequestFactory().get("/auth/")
        self.adapter = InvitedUserSocialAccountAdapter(self.request)
        self.user = get_user_model().objects.create(username="one", email="One@example.org")

    def login(self, *emails):
        return Mock(is_existing=False, email_addresses=[
            SimpleNamespace(email=value, verified=verified) for value, verified in emails
        ])

    def test_one_unambiguous_verified_identity_can_connect(self):
        login = self.login(("one@example.org", True), ("unrelated@example.org", False))
        self.adapter.pre_social_login(self.request, login)
        login.connect.assert_called_once_with(self.request, self.user)

    @patch("apps.core.adapters.messages.error")
    def test_ambiguous_or_unverified_identity_cannot_connect(self, _error):
        get_user_model().objects.create(username="other", email="ONE@example.org")
        get_user_model().objects.create(username="third", email="third@example.org")
        for emails in [
            [("one@example.org", True)], [("third@example.org", False)],
            [("third@example.org", True), ("one@example.org", True)], [(" ", True)],
        ]:
            login = self.login(*emails)
            with self.subTest(emails=emails), self.assertRaises(ImmediateHttpResponse):
                self.adapter.pre_social_login(self.request, login)
            login.connect.assert_not_called()
