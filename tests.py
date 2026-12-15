from unittest.mock import patch
from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.test import TestCase, Client, override_settings
from django.conf import settings

from apps.about.models import Profile
from apps.projects.models import Project
from apps.contact.models import ContactMessage
from apps.skills.models import Skill


@override_settings(STORAGES={**settings.STORAGES, "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class StudioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser("owner", password="test-only")
        cls.profile = Profile.objects.create(username="aamir-khan", full_name="Test Owner")
        cls.other = Profile.objects.create(username="other", full_name="Other")
        cls.category = cls.profile.skill_categories.create(name="Backend")
        cls.other_project = cls.other.projects.create(title="Another project")

    def setUp(self):
        self.client.force_login(self.admin)

    def test_access(self):
        anonymous = Client()
        self.assertRedirects(anonymous.get("/dashboard/"), "/dashboard/login/?next=/dashboard/")
        staff = get_user_model().objects.create_user("staff", is_staff=True)
        anonymous.force_login(staff)
        self.assertEqual(anonymous.get("/dashboard/inbox/").status_code, 302)
        self.assertEqual(self.client.get(f"/dashboard/projects/{self.other_project.pk}/").status_code, 404)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        self.assertEqual(csrf_client.post("/dashboard/skills/new/", {}).status_code, 403)

    def test_pages(self):
        for section in ("profile", "projects", "skills", "categories", "inbox", "gallery", "technologies"):
            with self.subTest(section=section):
                url = f"/dashboard/{section}/"
                self.assertEqual(self.client.get(url).status_code, 200)
                if section not in ("profile", "inbox"):
                    self.assertEqual(self.client.get(url + "new/").status_code, 200)
        self.assertContains(self.client.get("/dashboard/"), "Test Owner")

    def test_skills(self):
        data = {"category": self.category.pk, "name": "Python", "proficiency": 99}
        url = "/dashboard/skills/"
        self.assertEqual(self.client.post(url + "new/", {**data, "proficiency": 105}).status_code, 200)
        self.assertFalse(Skill.objects.exists())
        self.assertRedirects(self.client.post(url + "new/", data), url)
        skill = Skill.objects.get()
        self.client.post(f"/dashboard/categories/{self.category.pk}/delete/")
        self.assertTrue(Skill.objects.exists())
        self.client.post(f"{url}{skill.pk}/", {**data, "proficiency": 80})
        skill.refresh_from_db()
        self.assertEqual(skill.proficiency, 80)
        self.client.post(f"{url}{skill.pk}/delete/")
        self.assertFalse(Skill.objects.exists())

    def test_project_profile_and_inbox(self):
        self.assertRedirects(self.client.post("/dashboard/profile/", {
            "full_name": "Edited", "title": "Developer", "bio": "Bio",
            "username": "other", "email": "test@example.org",
        }), "/dashboard/profile/")
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.username, "aamir-khan")
        self.assertEqual(self.profile.full_name, "Edited")
        data = {"title": "Project A", "description": "Test", "short_description": "Test",
                "order": 2, "is_featured": "on", "owner": self.other.pk}
        self.assertRedirects(self.client.post("/dashboard/projects/new/", data), "/dashboard/projects/")
        project = Project.objects.get(title="Project A")
        self.assertEqual(project.owner, self.profile)
        self.assertTrue(project.is_featured)
        message = ContactMessage.objects.create(profile=self.profile, name="Tester", subject="Hello")
        self.assertContains(self.client.get("/dashboard/"), "Hello")
        self.assertRedirects(self.client.post(f"/dashboard/inbox/{message.pk}/"), "/dashboard/inbox/")
        message.refresh_from_db()
        self.assertTrue(message.is_read)

    def test_uploads(self):
        profile_data = {"full_name": "Owner", "title": "Dev",
                        "email": "owner@example.org", "bio": "Test"}
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            invalid = SimpleUploadedFile("invalid.pdf", b"invalid")
            result = self.client.post("/dashboard/profile/", {**profile_data, "resume": invalid})
            self.assertContains(result, "Upload a PDF resume.")
            image = BytesIO()
            Image.new("RGB", (3, 3)).save(image, format="PNG")
            data = {**profile_data, "profile_image": SimpleUploadedFile("test.png", image.getvalue())}
            self.assertRedirects(self.client.post("/dashboard/profile/", data), "/dashboard/profile/")
            self.profile.refresh_from_db()
            self.assertTrue(self.profile.profile_image.name.endswith(".png"))
            self.assertContains(self.client.get("/dashboard/"), self.profile.profile_image.url)
            self.assertRedirects(self.client.post("/dashboard/profile/", {
                **profile_data, "profile_image-clear": "on",
            }), "/dashboard/profile/")
            self.profile.refresh_from_db()
            self.assertFalse(self.profile.profile_image)

    @override_settings(RESEND_API_KEY="test-only")
    @patch("admin_dashboard.views.notify_owner")
    def test_notification_retry(self, notify):
        self.profile.email = "owner@example.org"
        self.profile.save()
        msg = ContactMessage.objects.create(profile=self.profile, recipient_email=self.profile.email)
        url = f"/dashboard/inbox/{msg.pk}/"
        self.assertContains(self.client.get(url), "Send notification")
        notify.assert_not_called()
        self.assertRedirects(self.client.post(url, {"action": "notify"}), url)
        notify.assert_called_once_with(msg)
        msg.refresh_from_db()
        self.assertFalse(msg.is_read)
        msg.recipient_email = "old@example.org"
        msg.save()
        self.client.post(url, {"action": "notify"})
        notify.assert_called_once()

    @override_settings(RESEND_API_KEY="")
    def test_key_management(self):
        from apps.contact.credentials import get_key
        from apps.contact.models import NotificationSettings

        path = "/dashboard/email/"
        self.assertContains(self.client.get(path), "Resend API key not set")
        first = "re_" + "x" * 32
        second = "re_" + "y" * 32
        payload = {"api_key": first, "action": "save", "password": "incorrect"}
        self.assertRedirects(Client().get(path), "/dashboard/login/?next=/dashboard/email/")
        self.assertNotContains(self.client.post(path, payload), first)
        self.assertFalse(NotificationSettings.objects.exists())
        payload["password"] = "test-only"
        self.assertRedirects(self.client.post(path, payload), path)
        self.assertNotIn(first, NotificationSettings.objects.get().encrypted_key)
        page = self.client.get(path)
        self.assertNotContains(page, first)
        self.assertContains(page, "Resend API key set")
        self.assertContains(page, "key-status configured")
        self.assertEqual(get_key(self.profile.pk), first)
        self.assertFalse(get_key(self.other.pk))
        with override_settings(SECRET_KEY="changed-secret"):
            self.assertFalse(get_key(self.profile.pk))
            fresh = Client()
            fresh.force_login(self.admin)
            self.assertContains(fresh.get(path), "API key needs replacement")
        self.assertRedirects(self.client.post(path, {**payload, "api_key": second}), path)
        self.assertEqual(get_key(self.profile.pk), second)
        self.client.post(path, {"action": "remove", "password": "wrong"})
        self.assertEqual(get_key(self.profile.pk), second)
        self.assertRedirects(self.client.post(path, {"action": "remove", "password": "test-only"}), path)
        self.assertFalse(get_key(self.profile.pk))

    @override_settings(RESEND_API_KEY="")
    @patch("apps.contact.notifications.HTTPSConnection")
    def test_saved_key_used_for_test_and_contact(self, connect):
        from django.core.cache import cache
        from apps.contact.credentials import set_key
        cache.clear()
        self.addCleanup(cache.clear)
        key = "re_" + "z" * 32
        set_key(self.profile, key)
        self.profile.email = "owner@example.org"
        self.profile.save()
        response = connect.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"id":"sample"}'
        self.client.post("/dashboard/email/", {"action": "test", "to": "other@example.org"})
        self.client.post("/dashboard/email/", {"action": "test"})
        self.assertEqual(connect.call_count, 1)
        self.assertEqual(ContactMessage.objects.count(), 0)
        result = self.client.post("/api/v1/contact/?username=aamir-khan", {
            "name": "Visitor", "email": "visitor@example.org", "subject": "Test", "message": "Hi",
        })
        self.assertTrue(result.json()["data"]["email_sent"])
        self.assertNotContains(result, key, status_code=201)
        self.assertEqual(connect.call_count, 2)
        for call in connect.return_value.request.call_args_list:
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer " + key)
            self.assertIn(b'owner@example.org', call.kwargs["body"])
